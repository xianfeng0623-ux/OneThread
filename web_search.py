"""Public web source for Shiwen. No external calls during setup, startup or settings reads."""
import json,os,re,shutil,subprocess,threading,time,hashlib
from pathlib import Path
from urllib.parse import urlsplit,parse_qsl,urlencode,urlunsplit
import win32crypt
import httpx

ROOT=Path(__file__).resolve().parent
BRIDGE=ROOT/'vendor/dsh-search/shiwen.mjs'
import install_layout
FILE=install_layout.DATA/'web-search.dpapi'
LOCK=threading.RLock()
ENTROPY=b'shiwen-web-search-v1'
PROVIDERS=('grok','tavily','exa','tinyfish','firecrawl')
MODES=('quick','deep','verify')
DEFAULT=dict(order=[],keys={},model='grok-4-1-fast-reasoning',endpoint='https://api.x.ai',x=False,
             mode='quick',extract='',background=False)
CACHE={}
HISTORY=[]
revision=0
cursor=0
GITHUB=re.compile(r'https://github\.com/[a-zA-Z0-9-]{1,100}/[\w.-]{1,100}/(?:(?:issues|pull)/[1-9]\d{0,14}|releases/(?:latest|tag/[\w.+/-]{1,100}))/?\Z',re.ASCII)

def node():
    if install_layout.RELEASE:return install_layout.node()
    return shutil.which('node.exe') or next((str(p) for p in [Path(r'D:\DSH\installs\nodejs\node.exe'),Path(r'C:\Program Files\nodejs\node.exe')] if p.is_file()),None)

def load():
    if not FILE.exists():return {**DEFAULT,'keys':{},'order':[]}
    return json.loads(win32crypt.CryptUnprotectData(FILE.read_bytes(),ENTROPY,None,None,1)[1])

def command(body):
    global revision
    with LOCK:
        cfg=load()
        if body.get('op')=='save':
            order=body.get('order');mode=body.get('mode')
            if not isinstance(order,list) or any(k not in PROVIDERS for k in order) or len(order)!=len(set(order)) or mode not in MODES:
                raise ValueError('请检查搜索来源及顺序')
            endpoint=str(body.get('endpoint',cfg['endpoint'])).strip().rstrip('/')
            model=str(body.get('model',cfg['model'])).strip()
            if not re.fullmatch(r'https://[A-Za-z0-9.-]+(?::\d{1,5})?(?:/[\w.-]+)*|http://(?:localhost|127\.0\.0\.1):\d{1,5}(?:/[\w.-]+)*',endpoint):
                raise ValueError('Grok 地址仅接受 HTTPS 或本机 HTTP 服务地址')
            if not re.fullmatch(r'[\w./:-]{1,128}',model):raise ValueError('请检查 Grok 模型名')
            keys=cfg['keys']
            for k in PROVIDERS:
                if k in body.get('clear',[]):keys.pop(k,None)
                v=str(body.get('keys',{}).get(k,'')).strip()
                if v:
                    parts=v.split(',') if k=='tavily' else [v]
                    if len(parts)>10 or any(not re.fullmatch(r'[\x21-\x7e]{1,2048}',p.strip()) for p in parts):
                        raise ValueError('密钥格式有误')
                    keys[k]=','.join(dict.fromkeys(p.strip() for p in parts))
                elif k=='grok' and k in keys and endpoint!=cfg['endpoint']:
                    raise ValueError('修改接口地址需要重新输入或清除原 Grok 密钥')
            for k in order:
                if not keys.get(k):raise ValueError(k+' 未填写密钥，请填写或取消启用')
            ex=body.get('extract','')
            if ex and (ex not in ('tavily','firecrawl') or ex not in order):raise ValueError('正文提取服务须同时开启')
            cfg=dict(order=order,keys=keys,model=model,endpoint=endpoint,x=body.get('x') is True,
                     mode=mode,extract=ex,background=body.get('background') is True)
            FILE.parent.mkdir(parents=True,exist_ok=True)
            tmp=FILE.with_suffix('.tmp')
            tmp.write_bytes(win32crypt.CryptProtectData(json.dumps(cfg).encode(),'Shiwen web search',ENTROPY,None,None,1))
            tmp.replace(FILE);revision+=1;CACHE.clear()
        elif body.get('op')!='state':raise ValueError('无法识别网页搜索设置')
        return dict(**{k:v for k,v in cfg.items() if k!='keys'},saved=list(cfg['keys']),
                    node=bool(node()),history=HISTORY[:12])

def invoke(payload,alive):
    if not alive():raise InterruptedError
    path=node()
    if not path:raise ValueError('缺少 Node.js 22+')
    env={k:v for k,v in os.environ.items() if k.upper() in {
        'PATH','SYSTEMROOT','WINDIR','SYSTEMDRIVE','TEMP','TMP','USERPROFILE','LOCALAPPDATA','APPDATA',
        'HTTP_PROXY','HTTPS_PROXY','NO_PROXY','LANG'}}
    env['NODE_USE_ENV_PROXY']='1'
    with subprocess.Popen([path,str(BRIDGE)],cwd=BRIDGE.parent,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,env=env,creationflags=subprocess.CREATE_NO_WINDOW) as proc:
        # Drain stdout while keeping stdin open for cancellation of the MCP session.
        data=[]
        t=threading.Thread(target=lambda:data.append(proc.stdout.read()),daemon=True);t.start()
        try:
            proc.stdin.write(json.dumps(payload).encode()+b'\n');proc.stdin.flush()
            start=time.monotonic()
            while proc.poll() is None:
                if not alive() or time.monotonic()-start>65:
                    try:proc.stdin.write(b'stop\n');proc.stdin.flush();proc.wait(timeout=4)
                    except (BrokenPipeError,subprocess.TimeoutExpired):pass
                    if not alive():raise InterruptedError
                    raise ValueError('网页搜索超时')
                time.sleep(.12)
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
            t.join(2)
        if not data or not data[0] or proc.returncode:raise ValueError('网页搜索程序未正常返回')
        r=json.loads(data[0])
        if r.get('error'):raise ValueError('网页读取失败 · '+r['error'])
        return r

def safe_url(value):
    if not isinstance(value,str) or len(value)>1800 or re.search(r'[\s\\\x00-\x1f]',value):return ''
    try:
        u=urlsplit(value);h=u.hostname or ''
        if u.scheme!='https' or u.port not in (443,None) or u.username is not None or u.password is not None:return ''
        if not re.fullmatch(r'[a-z0-9.-]+\.[a-z]{2,63}',h) or h.endswith(('.local','.localhost','.internal','.lan','.home','.test','.invalid')):return ''
        params=[(k,v) for k,v in parse_qsl(u.query) if not re.match(r'utm_|fbclid|gclid|ref$|token|auth|signature|key$|api_key|access_token',k,re.I)]
        return urlunsplit(('https',h,u.path or '/',urlencode(params),''))
    except ValueError:return ''

def convert(items):
    found={}
    for x in items:
        url=safe_url(x.get('url'))
        if not url:continue
        title=str(x.get('title') or urlsplit(url).hostname)[:200]
        text=str(x.get('text') or title).strip()[:1800]
        if url in found and len(found[url]['body'])>=len(text):continue
        uid=hashlib.sha256(url.encode()).hexdigest()[:32]
        found[url]=dict(source='web',uid=uid,thread=uid,title=title,url=url,body=text,
              kind='网页摘要' if x.get('text') else '网页标题',provider=x['provider'],part=None,start=None,end=None,parent=None,published=None)
    return list(found.values())

def extract(row,service,key):
    # Only the configured provider receives the selected public URL. No local fetch of arbitrary pages.
    url=safe_url(row['url'])
    if not url:return ''
    tav=service=='tavily'
    endpoint='https://api.tavily.com/extract' if tav else 'https://api.firecrawl.dev/v2/scrape'
    data={'urls':[url]} if tav else dict(url=url,formats=['markdown'],onlyMainContent=True)
    with httpx.stream('POST',endpoint,json=data,headers={'Authorization':'Bearer '+key.split(',')[0]},
                      timeout=httpx.Timeout(10,connect=4),follow_redirects=False) as r:
        r.raise_for_status();buf=bytearray()
        for chunk in r.iter_bytes():
            buf.extend(chunk)
            if len(buf)>2500000:raise ValueError()
        raw=json.loads(buf)
    text=raw['results'][0]['raw_content'] if tav else raw['data']['markdown']
    return text.strip()[:12000] if isinstance(text,str) and len(text.strip())>=60 else ''

def github(q,alive,note):
    note('GitHub · 读取指定公开链接')
    r=invoke(dict(query=q,github=True),alive)
    text=r.get('content','')
    rows=[dict(source='github',uid=q,thread=q,title=q.removeprefix('https://github.com/'),
               kind='GitHub 原文',body=text,url=q,part=None,start=None,end=None,parent=None,published=None)] if text else []
    return dict(rows=rows,errors=['仅取得部分内容'] if r.get('partial') else [],opened=len(rows),
           log=[dict(site='github',op='github-read',q=q,read='指定公开链接',n=len(rows),ref=q,error='')])

def fetch(q,cfg,alive,note,prior,score,root):
    global cursor
    import retrieval
    from verification import query
    logs=list(cfg.get('_lookup',[]));errors=[]
    def result(rows):
        return dict(rows=rows,errors=errors,opened=sum(r['kind']=='网页正文' for r in rows),log=logs)
    def fail(err):
        errors.append(err);logs.append(dict(site='web',op='search',q=q,read='网页搜索',n=0,error=err))
        return result([])
    with LOCK:
        settings=load();version=revision
        order=settings['order']
        if not order:return fail('请先在设置中配置网页搜索')
        if not cfg.get('_oneShot') and not settings['background']:return fail('未授权后台网页搜索')
        if not query(q):return fail('请使用公开检索词')
        q=query(q)
        mode=cfg.get('_webMode') or settings['mode']
        if mode not in MODES:return fail('未知检索方式')
        keys={k:settings['keys'][k] for k in order}
        if 'tavily' in keys:
            parts=keys['tavily'].split(',');n=cursor%len(parts);cursor+=1
            keys['tavily']=','.join(parts[n:]+parts[:n])
    def active():return alive() and version==revision
    if not active():raise InterruptedError
    depth=cfg.get('depth',3)
    if '_selection' in cfg:
        hits=cfg['_selection']
    else:
        tag=(mode,q)
        with LOCK:cached=CACHE.get(tag)
        if cached and time.monotonic()-cached[0]<480:
            response=cached[1];cached=True
        else:
            note('网页搜索 · '+mode+' · '+' / '.join(order))
            try:response=invoke({**settings,'keys':keys,'query':q,'mode':mode},active)
            except ValueError as ex:return fail(str(ex)[:75])
            cached=False
            with LOCK:
                if version!=revision:raise InterruptedError
                if response['items']:
                    CACHE[tag]=(time.monotonic(),response)
                    while len(CACHE)>48:CACHE.pop(next(iter(CACHE)))
        if not active():raise InterruptedError
        items=convert(response['items'])
        for a in response['logs']:
            status=a['error']
            if status and not items:errors.append(a['id']+' '+status)
            logs.append(dict(site='web',op='search',q=q,read=a['id']+(' · 缓存' if cached else ' · '+str(a['ms'])+' ms'),n=a['count'],error=status,sample=len(items)))
        with LOCK:
            HISTORY.insert(0,dict(at=int(time.time()),mode=mode,cached=cached,logs=response['logs'],total=len(items)))
            del HISTORY[12:]
        if not items:return fail('未取得可用网页')
        hits,_=retrieval.shortlist(root,q,items,prior,score,depth,cfg.get('_focus',''))
        if not hits and cfg.get('_oneShot'):hits=items
        if cfg.get('_discover') and hits:return dict(candidates=hits,log=logs,errors=errors,rows=[])
    rows=[];service=settings['extract'];until=time.monotonic()+31
    for hit in hits[:depth]:
        if not active():raise InterruptedError
        row=hit.copy()
        if service and time.monotonic()<until:
            note('网页正文 · '+service+' · '+row['title'][:50])
            try:body=extract(row,service,keys[service])
            except Exception:body=''
            if not active():raise InterruptedError
            if body:row.update(body=body,kind='网页正文')
            else:errors.append('正文提取未成功，已保留摘要')
            logs.append(dict(site='web',op='read',read=service+' · 正文',q=q,n=int(bool(body)),error='' if body else '未取得正文',ref=row['url']))
        rows.append(row)
        if cfg.get('_partial'):cfg['_partial']([row])
    answer=result(rows)
    answer['route']=[{k:v for k,v in a.items() if k in ('read','n','error')} for a in logs[:12]]
    return answer

def ready(background=False):
    with LOCK:
        try:
            if not FILE.exists():return False
            cfg=load()
            return bool(cfg['order']) and bool(node()) and (not background or cfg['background'])
        except Exception:return False

"""Bounded access to typed actions from the installed Shiwen·Vine skill."""
from pathlib import Path
from urllib.parse import urlsplit
import json, os, re, sys, tempfile, time, subprocess, threading, uuid
from collections import defaultdict
BASE=Path(__file__).resolve().parent
import install_layout
HOME=install_layout.COLLECTOR
SKILL=install_layout.VINE
sys.path.insert(0,str(SKILL))
import open_readers,web_search,knowledge_spaces,bili_profiles
try:
    if install_layout.RELEASE and not (SKILL/'vine.py').is_file():raise ImportError()
    import vine
except ImportError:
    vine=None
from github_source import GitHubReader
LABEL={'bilibili':'B 站','zhihu':'知乎','tieba':'贴吧','forum':'中文论坛','qq':'授权 QQ 群'}
DOMESTIC=('bilibili','zhihu','tieba','forum')
SEARCH={'bilibili':'bili-search','zhihu':'zhihu-web-search','tieba':'tieba-web-search','forum':'forum-search'}
READ={'bilibili':{'bili-read'},'zhihu':{'zhihu-web-read'},'tieba':{'tieba-web-read'},'forum':{'forum-read'}}
FORUMS=['opensuse-cn','100ask','flarum-cn']
ABROAD=('github',*open_readers.LABEL,'web')
LABEL.update(open_readers.LABEL)
DEFAULT=('bilibili','github') if install_layout.RELEASE else DOMESTIC+('github',)
LABEL.update(web='网页搜索',github='GitHub',youtube='YouTube',reddit='Reddit')
SEARCH.update(youtube='youtube-search',reddit='reddit-search')
def words(s):
    terms=re.findall(r"[a-z0-9][a-z0-9.#+_-]+|[\u4e00-\u9fff]+",str(s).lower())
    return set(word for t in terms for word in ([t.strip('.')] if t.isascii() else (t[k:k+2] for k in range(len(t)-1))) if word not in {'如何','这个','什么','使用','哪些','怎么','可以','免费','官方','实测','问题','需要','中文','通过'})
def score(q,r):
    tokens=words(q)
    if not tokens:tokens={q.strip().lower()}
    title=str(r.get("title") or "").lower()
    body=str(r.get('body') or '').lower()
    return sum((4 if t in title else 1 if t in body else 0)*(3 if t.isascii() else 1) for t in tokens)
def public_url(url):
    try:
        u=urlsplit(url or '')
        if u.scheme in ('http','https') and u.hostname and not u.username and len(url)<=2000:return url
    except ValueError:pass
    return ''
def safe_error(raw,status):
    code=str(raw.get('code') or '')
    if not re.fullmatch(r'[A-Z0-9_]{2,60}',code):code=''
    return code or ('LOGIN_REQUIRED' if raw.get('status')=='login_required' else '读取不完整' if status=='partial' else '未能读取，请检查登录与可用性')
def compact(row):
    out={k:row.get(k) for k in ('source','uid','thread','parent','part','title','kind','url','start','end','published','body','author')}
    out['url']=public_url(out['url'])
    out['body']=str(out['body'] or '').strip()
    out['title']=str(out['title'] or '').strip()[:240]
    out['uid']=str(out['uid'] or out['url'])[:500]
    out['thread']=str(out['thread'] or out['uid'])[:400]
    return out

import retrieval

class Collector:
    def __init__(self,root):
        self.root=Path(root)
        self.index_root=self.root.parent
        self.root.mkdir(parents=True,exist_ok=True)
        self.gate=defaultdict(float)
        self.github=GitHubReader(self.root)
    def action(self,op,args,folder):
        if not knowledge_spaces.allowed('collector'):raise ValueError('当前知识空间未授权使用个人采集器')
        if vine is None:raise ValueError('未安装本机采集组件，仍可单独选择公开论坛')
        args=vine.validate_action(op,args)
        task={'op':op,'args':json.dumps(args,ensure_ascii=False),'id':uuid.uuid4().hex,'attempts':0}
        driver=vine.Collector(folder,{'collector':str(HOME),'timeout':60})
        raw,rows,status,err=driver.collect(task)
        error=safe_error(raw,status) if status in ('failed','partial') or err else ''
        return raw,[compact(r) for r in rows if r.get('source') in LABEL],error
    journal=None
    def fetch(self,site,q,cfg,alive,note,prior=()):
        if not self.journal:return self._fetch(site,q,cfg,alive,note,prior)
        action=('单次检索' if cfg.get('_oneShot') else '线索预查' if cfg.get('_preview') else
                '查找候选' if cfg.get('_discover') else '定向阅读' if '_selection' in cfg else '寻迹')
        opts=dict(cfg)
        opts['_accessMode']=('个人采集器' if site in DOMESTIC or site in ('reddit','youtube') and
                             ('sites' not in opts or site=='reddit' and os.getenv('REDDIT_CONTACT') and
                              (os.getenv('REDDIT_ACCESS_TOKEN') or os.getenv('REDDIT_REFRESH_TOKEN'))) else
                             '网页检索服务' if site=='web' else '公开')
        result={};failed=[];aborted=False
        try:
            result=self._fetch(site,q,opts,alive,note,prior)
            return result
        except InterruptedError:
            aborted=True;raise
        except Exception as ex:
            failed=[type(ex).__name__];raise
        finally:
            until=self.gate[site]
            if site=='github':until=max([until,*self.github.until.values()])
            self.journal.record(site,action,opts['_accessMode'],len(result.get('candidates') or result.get('rows',[])),
                                result.get('errors') or failed,until,aborted)

    def _fetch(self,site,q,cfg,alive,note,prior=()):
        accounts=open_readers.accounts
        bili=site=='bilibili'
        if not bili and site not in accounts.FIELDS:return self._read(site,q,cfg,alive,note,prior)
        def denied(msg):
            return dict(rows=[],errors=[msg],opened=0,log=[dict(site=site,q=q,read='身份不可用',n=0,op='scope',error=msg)])
        try:
            if bili:
                stamp,_=bili_profiles.resolve()
                mode=bili_profiles.LABELS[stamp[2]]
            else:_,mode,stamp=accounts.reader(site)
        except ValueError as ex:
            cfg['_accessMode']='未确认'
            return denied(str(ex))
        cfg['_accessMode']=mode
        legacy=site in ('youtube','reddit') and ((site=='reddit' and mode=='原环境配置') or
            ('sites' not in cfg and not cfg.get('publicReaders') and stamp[1]==0))
        if legacy:cfg['_accessMode']='原环境配置'
        if any(row.get('accessRevision',stamp[1])!=stamp[1] for row in cfg.get('_lookup',[])):
            return denied('来源身份已变化，请重新检索')
        if bili and '_selection' in cfg:
            lookup=cfg.get('_lookup') or []
            if not lookup or (lookup[0].get('accessMode'),lookup[0].get('accessRevision'))!=(mode,stamp[1]):
                return denied('来源身份已变化，请重新检索')
        opts=dict(cfg,_readerStamp=stamp,_legacyReader=legacy)
        def same():return bili_profiles.current(stamp) if bili else accounts.current(site,stamp)
        def allowed():return alive() and same()
        try:
            result=self._read(site,q,opts,allowed,note,prior)
        except InterruptedError:
            if alive() and not same():return denied('来源身份已变化，请重新检索')
            raise
        if not same():return denied('来源身份已变化，请重新检索')
        if result.get('candidates') and result.get('log'):
            result['log'][0].update(accessRevision=stamp[1],accessMode=mode)
        return result

    def _read(self,site,q,cfg,alive,note,prior):
        stamp=cfg.get('_readerStamp')
        scoped=site=='bilibili' and stamp and stamp[2]!='legacy'
        if site in DOMESTIC and not scoped and not knowledge_spaces.allowed('collector'):
            return dict(rows=[],errors=['该空间未授权个人采集器'],opened=0,log=[dict(site=site,q=q,read='授权不足',n=0,op='scope',error='请在空间设置中授权')])
        if site=='web':return web_search.fetch(q,cfg,alive,note,prior,score,self.index_root)
        if site=='github' and web_search.GITHUB.fullmatch(q):return web_search.github(q,alive,note)
        # Legacy Vine callers can still supply API credentials through the original environment.
        if site in open_readers.LABEL and not cfg.get('_legacyReader'):
            if self.gate[site]>time.time():
                return dict(rows=[],errors=['来源冷却中'],opened=0,log=[dict(site=site,q=q,read='冷却中',n=0,op='cooldown',error='来源冷却中')])
            result=open_readers.collect(site,q,cfg,alive,note,prior,score,self.index_root)
            if any(re.search('429|403|冷却|FloodWait|TooManyRequests|限流',s) for s in result.get('errors',())):
                self.gate[site]=time.time()+600
            return result
        if site=='github':return self.github.fetch(q,alive,note,prior,score,cfg,self.index_root)
        docs=[];log=[];errors=[];seen=set();opened=0
        def record(action,level,count,reason='',ref=''):
            log.append(dict(site=site,op=action,q=q,read=level,n=count,error=reason,ref=ref))
        def result():
            return {'rows':docs,'log':log,'errors':errors,'opened':opened}
        with tempfile.TemporaryDirectory(prefix='read-',dir=self.root,ignore_cleanup_errors=True) as tmp:
            folder=Path(tmp)
            def call(op,args,level):
                if self.gate[site]>time.time():
                    record(op,level,0,'来源冷却中');errors.append('来源冷却中');return {},[]
                if not alive():raise InterruptedError()
                note(LABEL[site]+' · '+level+' · '+q)
                try:
                    if scoped:
                        if vine is None:raise ValueError('未安装本机采集组件')
                        raw,rows,err=bili_profiles.collect(op,vine.validate_action(op,args),folder,stamp)
                        rows=[compact(r) for r in rows if r.get('source')=='bilibili']
                    else:raw,rows,err=self.action(op,args,folder)
                except InterruptedError:raise
                except Exception as e:
                    raw,rows,err={},[],type(e).__name__
                if err:
                    errors.append(err)
                    if re.search('LOGIN|AUTH|BLOCK|LIMIT|429|FORBIDDEN|RISK|BUSY|TIMEOUT',err):
                        self.gate[site]=time.time()+(25 if 'BUSY' in err else 600)
                record(op,level,len(rows),err,public_url(rows[0]['url']) if rows else '')
                return raw,rows
            def add(items):
                for d in items:
                    k=(d['source'],d['uid'])
                    if not d['body'] or d['kind'] in ('snippet','answer_summary') or k in seen:continue
                    if d['source']!=site or not d['url']:continue
                    seen.add(k);docs.append(d)
            depth=cfg.get('depth',3)
            if '_selection' in cfg:
                good=cfg['_selection']
                log.extend(cfg['_lookup'])
            else:
                args={'query':q[:90]}
                if site=='tieba':args.update(forum=cfg.get('bar') or '人工智能',limit=10)
                if site=='forum':args.update(name=cfg.get('forum') if cfg.get('forum') in FORUMS else FORUMS[0])
                raw,hits=call(SEARCH[site],args,'搜索')
                if not hits:return result()
                note(LABEL[site]+' · 本地筛选 '+str(len(hits))+' 条候选')
                good,method=retrieval.shortlist(self.index_root,q,
                    [h for h in hits if h.get('source')==site and public_url(h.get('url'))],prior,score,depth,cfg.get('_focus',''))
                log[-1].update(relevant=len(good),sample=len(hits),method=method)
                if cfg.get('_discover') and good:
                    return dict(candidates=good,rows=[],log=log,errors=errors)
                good=good[:depth]
            def read(hit):
                if site=='bilibili':
                    bv=hit['thread']
                    if not re.fullmatch(r'BV[A-Za-z0-9]{10}',bv):return
                    parts=[1]
                    for part in parts:
                        meta,rr=call('bili-read',dict(ref=bv,part=part),'正文 P'+str(part))
                        add(rr)
                        if not rr:break
                        if part==1:
                            listing=meta.get('part_list') or []
                            other=[v for v in listing if v.get('part',1)>1]
                            other.sort(key=lambda v:score(q,v),reverse=True)
                            parts.extend(v['part'] for v in other[:cfg.get('parts',2)-1])
                            log[-1]['coverage']=f'计划读取 {len(parts)} / {len(listing) or 1} 个分 P'
                            for a in ('time','root'):
                                cc=meta.get('components',{}).get('comments',{})
                                if not cc.get('received'):break
                                data={'ref':bv,'sections':['comments']}
                                if a=='time':data['sort']='time'
                                else:
                                    roots=[t for t in cc.get('threads',[]) if t.get('reply_count',0)]
                                    if not roots:continue
                                    data['root']=str(max(roots,key=lambda x:x['reply_count'])['rpid'])
                                add(call('bili-read',data,'新评论' if a=='time' else '楼中楼')[1])
                        needed=cfg.get('asr') and not any(x['kind']=='transcript' for x in rr)
                        if (needed or cfg.get('ocr')) and 0<(meta.get('duration') or 0)<=3600 and alive() and not self.gate[site]>time.time():
                            note('提取语音和画面文字 · P'+str(part))
                            media=self.media(folder,bv,part,needed,cfg.get('ocr'),alive,stamp if scoped else None)
                            added=media.get('rows',[])
                            add(compact(d) for d in added)
                            record('video-text','转写与画面',len(added),media.get('error',''))
                elif site=='zhihu':
                    ref=hit['url']
                    if hit['thread'].startswith('question:'):
                        _,summaries=call('zhihu-web-read',{'ref':ref,'section':'answers'},'回答列表')
                        ranked,method=retrieval.shortlist(self.index_root,q,
                            [dict(x,thread=x.get('url') or x.get('uid')) for x in summaries],(),score,2)
                        summaries=ranked or summaries[:2]
                        for index,h in enumerate(summaries[:2]):
                            if not h['url']:continue
                            _,r=call('zhihu-web-read',{'ref':h['url']},'回答全文');add(r)
                            if index==0 and r:add(call('zhihu-web-read',{'ref':h['url'],'section':'comments'},'回答评论')[1])
                    else:add(call('zhihu-web-read',{'ref':ref},'文章正文')[1])
                elif site=='tieba':
                    a={'ref':hit['thread'],'limit':18}
                    meta,posts=call('tieba-web-read',a,'楼层');add(posts)
                    root=next((t.get('root') or t.get('pid') for t in meta.get('threads',[]) if isinstance(t,dict) and (t.get('root') or t.get('pid'))),None)
                    if root and str(root).isdigit():add(call('tieba-web-read',{**a,'root':int(root)},'楼中楼')[1])
                elif site=='forum':
                    site_id,topic=hit['thread'].split(':')[:2]
                    if site_id in FORUMS:add(call('forum-read',{'name':site_id,'topic':int(topic)},'帖子及回复')[1])
                elif site in ABROAD:self.foreign_read(site,hit,call,add)
            for i,hit in enumerate(good[:depth],1):
                if not alive():raise InterruptedError()
                if self.gate[site]>time.time():
                    record('detail','暂停读取',0,'来源冷却中')
                    if '来源冷却中' not in errors:errors.append('来源冷却中')
                    break
                note(LABEL[site]+' · 读取 '+str(i)+' / '+str(len(good))+' · '+hit['title'][:58])
                start=len(docs)
                try:read(hit)
                except (KeyError,ValueError,TypeError,IndexError):
                    record('detail','跳过格式异常的结果',0,'资料格式不完整')
                    errors.append('资料格式不完整')
                if not alive():raise InterruptedError()
                if len(docs)>start:
                    opened+=1
                    if cfg.get('_partial'):cfg['_partial'](docs[start:])
            return result()


    def foreign_read(self,site,hit,call,add):
        ref=hit['thread']
        if site=='youtube':
            if not re.fullmatch(r'[A-Za-z0-9_-]{11}',ref):return
            add(call('youtube-videos',dict(ref=ref),'视频详情')[1])
            rows=call('youtube-comments',dict(ref=ref,limit=35,order='relevance'),'视频评论')[1]
        else:
            if not re.fullmatch(r'[a-z0-9]{1,16}',ref):return
            rows=call('reddit-thread',dict(ref=ref,limit=40),'帖子及讨论')[1]
        for r in rows:
            if not r['title']:r['title']=hit['title']
        add(rows)

    def media(self,folder,bv,part,asr,ocr,alive,stamp=None):
        if not stamp and not knowledge_spaces.allowed('collector'):raise ValueError('当前知识空间未授权使用个人采集器')
        target=folder/('frame'+str(part));target.mkdir()
        payload=bili_profiles.worker_payload(stamp) if stamp else None
        env=dict(os.environ,CN_DATA=str(target),TMP=str(target),TEMP=str(target))
        exe=install_layout.collector_python()
        p=subprocess.Popen([str(exe),'-B','-X','utf8',str(BASE/'media_text.py'),bv,str(part),str(int(asr)),str(int(ocr)),*(['--scoped'] if stamp else [])],
            cwd=target,env=env,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),stdin=subprocess.PIPE if stamp else subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        if stamp:
            with p.stdin:p.stdin.write(json.dumps(payload).encode())
        deadline=time.time()+1100
        while p.poll() is None:
            if not alive() or time.time()>deadline:
                p.terminate();p.wait(timeout=8)
                if not alive():raise InterruptedError()
                return {'error':'媒体处理超时'}
            time.sleep(.8)
        dest=target/'text.json'
        return json.loads(dest.read_text(encoding='utf8')) if dest.exists() else {'error':'媒体处理未完成'}

    def group(self,group,q):
        try:items=self._group(group,q)
        except Exception as ex:
            if self.journal:self.journal.record('qq','授权群检索','授权群',errors=[str(ex)])
            raise
        if self.journal:self.journal.record('qq','授权群检索','授权群',len(items))
        return items

    def _group(self,group,q):
        if not re.fullmatch(r'\d{5,14}',group):raise ValueError('请指定已授权的群号')
        if knowledge_spaces.active!=knowledge_spaces.MAIN:raise ValueError('该空间没有个人群聊读取权限')
        if vine is None:raise ValueError('未安装本机采集组件')
        bridge=vine.configured_qq_bridge(HOME)
        if not any(str(v['group_id'])==group for v in bridge.groups()):raise ValueError('未找到已授权群')
        with tempfile.TemporaryDirectory(dir=self.root) as tmp:
            driver=vine.Collector(Path(tmp),{'collector':str(HOME),'timeout':40,'qq_groups':[group]})
            a=vine.validate_action('qq-history',{'group':group,'count':50})
            _,rows,_,_=driver.collect({'op':'qq-history','args':json.dumps(a)})
            return [{'message':str(v.get('message_id') or v['uid']),'body':v['body'][:600]} for v in rows if score(q,v)>0][:8]


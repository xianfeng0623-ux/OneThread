"""Signed updates for the installed personal space. Installation always requires confirmation."""
import json, os, shutil, subprocess, threading, time
from pathlib import Path
from cryptography.exceptions import InvalidSignature
import install_layout as env
from concurrent.futures import ThreadPoolExecutor
from . import delta, packages as pkg

patches={}

ROOT=env.ROOT
BASE=env.DATA.parent/'updates' if env.RELEASE else env.DATA/'updates'
PREF=BASE/'settings.json'
CACHE=BASE/'cache'
NEXT=ROOT.with_name(ROOT.name+'.next')
OLD=ROOT.with_name(ROOT.name+'.previous')
LOCK=threading.RLock()
MODES=('ask','manual','download')
STATE={'stage':'idle'}
feed=None
is_available=env.RELEASE and (ROOT/'.onethread-install').is_file() and (ROOT/'release.pub').is_file()
DAY=86400
BUSY=('checking','downloading','assembling','restarting')

def preferences():
    p=dict(mode='ask',skip='',mirror='')
    if PREF.exists():p.update(json.loads(PREF.read_text('utf8')))
    return p

def atomic_write(path,content):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix('.tmp')
    tmp.write_bytes(content)
    tmp.replace(path)

def save(p):
    atomic_write(PREF,pkg.canonical(p))

def inventory():
    return json.loads((ROOT/'installed.json').read_bytes())

def describe():
    p=preferences()
    current=inventory() if env.RELEASE and (ROOT/'installed.json').is_file() else {}
    packages=current.get('packages',{})
    return dict(**STATE,available=is_available,channel=env.CHANNEL,version=(ROOT/'VERSION').read_text().strip(),
                options=p,components={k:v['size'] for k,v in packages.items() if k in pkg.OPTIONAL},
                rollback=is_available and (OLD/'installed.json').is_file())

def verified(raw):
    data=pkg.verify(raw,(ROOT/'release.pub').read_text('ascii').strip(),env.CHANNEL)
    if pkg.version(data['version'])<pkg.version(inventory()['version']):raise ValueError('远端版本较旧')
    return data

def latest(origin):
    path='/latest/download/' if env.CHANNEL=='stable' else '/download/beta/'
    with pkg.remote(origin+path+'updates.json') as resp:raw=resp.read(512*1024+1)
    if len(raw)>512*1024:raise ValueError('发行清单过大')
    return verified(raw),raw

def asset_url(data,item):
    origin=pkg.origin(preferences()['mirror'] or pkg.ORIGIN)
    tag='v'+data['version'] if env.CHANNEL=='stable' else 'beta'
    return origin+'/download/'+tag+'/'+item['name']

def plan(enabled):
    if not feed:raise ValueError('请先检查更新')
    return delta.select(pkg.plan(inventory(),feed,enabled),patches)

def offer(data,p,auto):
    global feed,patches
    current=inventory()
    if auto and (p['skip']==data['version'] or current['version']==data['version']):
        with LOCK:
            STATE.clear()
            STATE.update(stage='idle')
        return
    enabled=set(current['packages'])&set(pkg.OPTIONAL)
    choice=pkg.plan(current,data,enabled)
    existing=[k for k in choice['changed'] if k in current['packages']]
    def inspect(k):
        item=data['packages'][k]
        try:
            return delta.inspect(ROOT,current['packages'][k],item,asset_url(data,item))
        except Exception:
            # A mirror without range support needs explicit approval for the larger transfer.
            return None
    with ThreadPoolExecutor(max_workers=4) as pool:
        results=dict(zip(existing,pool.map(inspect,existing)))
    with LOCK:
        feed=data
        patches={k:v for k,v in results.items() if v}
        delta.select(choice,patches)
        STATE.clear()
        STATE.update(stage='checked',next=data['version'],choice=choice,
                     fallback=[k for k in existing if not results[k]],
                     sizes={k:data['packages'][k]['size'] for k in pkg.OPTIONAL},
                     notes=str(data.get('notes',''))[:750])
        if auto and p['mode']=='download' and choice['changed'] and not STATE['fallback']:start(choice)

def check(auto,background=False):
    with LOCK:
        p=preferences()
        if STATE['stage'] in BUSY+('ready',):return
        cached=False
        if auto:
            if p['mode']=='manual':return
            if 0<=time.time()-p.get('checked',0)<DAY:
                if STATE['stage']!='idle':return
                cached=True
        STATE.clear()
        STATE.update(stage='checking',error='')
    if background:
        threading.Thread(target=resolve,args=(auto,p,cached),daemon=True).start()
    else:
        resolve(auto,p,cached)

def resolve(auto,p,cached):
    try:
        if cached:
            try:
                data=verified((BASE/'last-signed.json').read_bytes())
            except (OSError,ValueError,KeyError,InvalidSignature):
                pass
            else:
                offer(data,p,auto)
                return
        data,raw=latest(pkg.origin(p['mirror'] or pkg.ORIGIN))
        atomic_write(BASE/'last-signed.json',raw)
        save(dict(p,checked=int(time.time())))
        offer(data,p,auto)
    except Exception as exc:
        with LOCK:
            message='签名无效，已拒绝更新' if isinstance(exc,InvalidSignature) else '无法验证发行清单，请检查网络或发行源，稍后重试。'
            STATE.clear()
            STATE.update(stage='error',error=message)

def schedule(stop):
    if not is_available:return
    def loop():
        delay=8
        while not stop.wait(delay):
            try:
                check(True)
                delay=3600 if STATE['stage']=='error' else 900
            except Exception:
                delay=3600
    threading.Thread(target=loop,name='OneThread-updates',daemon=True).start()

def discard_staging(folder):
    if not folder.exists():return
    if folder not in (NEXT,OLD) or folder.is_symlink() or folder.is_junction() or folder.resolve()!=ROOT.resolve().parent/folder.name:
        raise ValueError('更新目录异常')
    if not (folder/'.onethread-install').is_file():raise ValueError('更新目录已被占用')
    shutil.rmtree(folder)

def download(choice):
    try:
        done=0
        def progress(n,size):
            STATE.update(progress=round((done+n)*100/max(choice['size'],1)),component=k)
        for k in choice['changed']:
            item=feed['packages'][k]
            if k in patches:
                delta.download(CACHE,patches[k],progress)
                done+=patches[k].size
            else:
                pkg.fetch(asset_url(feed,item),item,CACHE,progress)
                done+=item['size']
        STATE.update(stage='assembling',component='',progress=100)
        discard_staging(NEXT)
        try:
            pkg.assemble(ROOT,NEXT,inventory(),feed,choice,CACHE,patches)
            if (NEXT/'release.pub').read_bytes()!=(ROOT/'release.pub').read_bytes():
                raise ValueError('发行公钥不一致')
        except Exception:
            discard_staging(NEXT)
            raise
        for k in choice['changed']:
            if k in patches:
                for _,offset in patches[k].entries:
                    try:delta.part_path(CACHE,patches[k],offset).unlink(missing_ok=True)
                    except OSError:pass
        STATE.update(stage='ready')
    except Exception:
        STATE.update(stage='error',error='未能准备更新，请检查网络、磁盘和文件校验。可重试，当前版本未改变。')

def start(choice):
    STATE.update(stage='downloading',progress=0,component='',error='',choice=choice)
    threading.Thread(target=download,args=(choice,),daemon=True).start()

def apply(rollback,stop):
    if rollback:
        if OLD.is_junction() or OLD.is_symlink() or not (OLD/'.onethread-install').is_file() or not (OLD/'installed.json').is_file():raise ValueError('没有可回退版本')
        discard_staging(NEXT)
        OLD.rename(NEXT)
        save(dict(preferences(),skip=inventory()['version']))
    elif STATE['stage']!='ready':raise ValueError('请先完成下载')
    if not (NEXT/'installed.json').is_file():raise ValueError('安装文件缺失')
    if not rollback:discard_staging(OLD)
    BASE.mkdir(parents=True,exist_ok=True)
    helper=BASE/'Switch.exe'
    shutil.copyfile(ROOT/'Switch.exe',helper)
    subprocess.Popen([str(helper),str(ROOT),str(os.getpid())],cwd=BASE,creationflags=subprocess.CREATE_NO_WINDOW)
    STATE.update(stage='restarting')
    threading.Timer(1.5,stop).start()

def command(body,stop):
    global feed
    import knowledge_spaces
    try:
        op=body.get('op')
        if op=='status':
            with LOCK:return describe()
        if not is_available or knowledge_spaces.active['id']!='home':
            raise ValueError('请在安装版的个人空间操作')
        if op=='check':
            check(bool(body.get('auto')),background=True)
            with LOCK:return describe()
        with LOCK:
            if STATE['stage'] in BUSY:return describe()
            p=preferences()
            if op=='save':
                mode=body['mode']
                if mode not in MODES:raise ValueError('无效模式')
                mirror=pkg.origin(body['mirror']) if body.get('mirror') else ''
                if mirror!=p['mirror']:
                    if STATE['stage']=='ready':raise ValueError('已有待安装更新')
                    feed=None
                    STATE.clear();STATE.update(stage='idle')
                    p.update(checked=0)
                save(dict(p,mode=mode,mirror=mirror))
            elif op=='skip' and feed and STATE['stage']=='checked':
                save(dict(p,skip=feed['version']))
                STATE.clear();STATE.update(stage='idle')
            elif op in ('plan','prepare') and STATE['stage']=='checked':
                choice=plan(body['components'])
                STATE.update(choice=choice)
                if op=='prepare' and (choice['changed'] or choice['removed']):start(choice)
            elif op in ('apply','rollback') and body.get('confirmed') is True:
                apply(op=='rollback',stop)
            else:raise ValueError('请重新检查更新')
            return describe()
    except Exception:return {'error':'操作未完成。请检查发行通道、签名、网络或安装状态。'}


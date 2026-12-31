"""Signed updates for the installed personal space. Installation always requires confirmation."""
import json, os, shutil, subprocess, threading, time
from pathlib import Path
from cryptography.exceptions import InvalidSignature
import install_layout as env
from . import packages as pkg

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

def plan(enabled):
    if not feed:raise ValueError('请先检查更新')
    return pkg.plan(inventory(),feed,enabled)

def offer(data,p,auto):
    global feed
    current=inventory()
    enabled=set(current['packages'])&set(pkg.OPTIONAL)
    choice=pkg.plan(current,data,enabled)
    feed=data
    STATE.clear()
    if auto and (p['skip']==data['version'] or current['version']==data['version']):
        STATE.update(stage='idle')
        return
    STATE.update(stage='checked',next=data['version'],choice=choice,
                 sizes={k:data['packages'][k]['size'] for k in pkg.OPTIONAL},
                 notes=str(data.get('notes',''))[:750])
    if auto and p['mode']=='download' and choice['changed']:start(choice)

def check(auto):
    # Don't hold the settings lock during a slow network request.
    with LOCK:
        p=preferences()
        if STATE['stage'] in BUSY+('ready',):return
        if auto:
            if p['mode']=='manual':return
            age=time.time()-p.get('checked',0)
            if 0<=age<DAY:
                if STATE['stage']!='idle':return
                try:
                    data=verified((BASE/'last-signed.json').read_bytes())
                except (OSError,ValueError,KeyError,InvalidSignature):
                    pass
                else:
                    if data['version']!=inventory()['version'] and p['skip']!=data['version']:
                        offer(data,p,True)
                    return
        STATE.update(stage='checking',error='')
    try:
        data,raw=latest(pkg.origin(p['mirror'] or pkg.ORIGIN))
        with LOCK:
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
        origin=pkg.origin(preferences()['mirror'] or pkg.ORIGIN)
        done=0
        def progress(n,size):
            STATE.update(progress=round((done+n)*100/max(choice['size'],1)),component=k)
        for k in choice['changed']:
            item=feed['packages'][k]
            url=origin+'/download/'+('v'+feed['version'] if env.CHANNEL=='stable' else 'beta')+'/'+item['name']
            pkg.fetch(url,item,CACHE,progress)
            done+=item['size']
        STATE.update(stage='assembling',component='',progress=100)
        discard_staging(NEXT)
        try:
            pkg.assemble(ROOT,NEXT,inventory(),feed,choice,CACHE)
            if (NEXT/'release.pub').read_bytes()!=(ROOT/'release.pub').read_bytes():
                raise ValueError('发行公钥不一致')
        except Exception:
            discard_staging(NEXT)
            raise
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
            check(bool(body.get('auto')))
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


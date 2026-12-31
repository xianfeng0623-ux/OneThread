"""Local user-initiated updates. Accept only a signed feed for this installed channel."""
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

def preferences():
    p=dict(mode='ask',skip='',mirror='')
    if PREF.exists():p.update(json.loads(PREF.read_text('utf8')))
    return p

def save(p):
    BASE.mkdir(parents=True,exist_ok=True)
    tmp=PREF.with_suffix('.tmp')
    tmp.write_bytes(pkg.canonical(p))
    tmp.replace(PREF)

def inventory():
    return json.loads((ROOT/'installed.json').read_bytes())

def describe():
    p=preferences()
    current=inventory() if env.RELEASE and (ROOT/'installed.json').is_file() else {}
    packages=current.get('packages',{})
    return dict(**STATE,available=is_available,channel=env.CHANNEL,version=(ROOT/'VERSION').read_text().strip(),
                options=p,components={k:v['size'] for k,v in packages.items() if k in pkg.OPTIONAL},
                rollback=is_available and (OLD/'installed.json').is_file())

def latest():
    global feed
    origin=pkg.origin(preferences()['mirror'] or pkg.ORIGIN)
    path='/latest/download/' if env.CHANNEL=='stable' else '/download/beta/'
    with pkg.remote(origin+path+'updates.json') as resp:raw=resp.read(512*1024)
    data=pkg.verify(raw,(ROOT/'release.pub').read_text('ascii').strip(),env.CHANNEL)
    if pkg.version(data['version'])<pkg.version(inventory()['version']):raise ValueError('远端版本较旧')
    feed=data
    return data

def plan(enabled):
    if not feed:raise ValueError('请先检查更新')
    return pkg.plan(inventory(),feed,enabled)

def discard_staging(folder):
    if not folder.exists():return
    if folder not in (NEXT,OLD) or folder.is_symlink() or folder.is_junction() or folder.resolve()!=ROOT.resolve().parent/folder.name:
        raise ValueError('更新目录异常')
    if not (folder/'.onethread-install').is_file():raise ValueError('更新目录已被占用')
    shutil.rmtree(folder)

def download(choice):
    try:
        origin=pkg.origin(preferences()['mirror'] or pkg.ORIGIN)
        for k in choice['changed']:
            item=feed['packages'][k]
            url=origin+'/download/'+('v'+feed['version'] if env.CHANNEL=='stable' else 'beta')+'/'+item['name']
            pkg.fetch(url,item,CACHE,lambda n,s:STATE.update(progress=round(n*100/s),component=k))
        STATE.update(component='',progress=100)
        discard_staging(NEXT)
        try:
            pkg.assemble(ROOT,NEXT,inventory(),feed,choice,CACHE)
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
    with LOCK:
        try:
            op=body.get('op')
            if op=='status':return describe()
            if not is_available or knowledge_spaces.active['id']!='home':
                raise ValueError('请在安装版的个人空间操作')
            if STATE['stage'] in ('downloading','restarting'):return describe()
            p=preferences()
            if op=='save':
                mode=body['mode']
                if mode not in MODES:raise ValueError('无效模式')
                mirror=pkg.origin(body['mirror']) if body.get('mirror') else ''
                save(dict(p,mode=mode,mirror=mirror))
            elif op=='skip' and feed:
                save(dict(p,skip=feed['version']))
                STATE.clear();STATE.update(stage='idle')
            elif op=='check':
                if body.get('auto') and (p['mode']=='manual' or time.time()-p.get('checked',0)<86400):return describe()
                if STATE['stage']=='ready':return describe()
                feed=None
                m=latest()
                save(dict(p,checked=int(time.time())))
                enabled=set(inventory()['packages'])&set(pkg.OPTIONAL)
                choice=plan(enabled)
                STATE.clear()
                STATE.update(stage='checked',next=m['version'],choice=choice,
                             sizes={k:m['packages'][k]['size'] for k in pkg.OPTIONAL},
                             notes=str(m.get('notes',''))[:750])
                if body.get('auto') and p['skip']==m['version']:STATE.update(stage='idle')
                elif body.get('auto') and p['mode']=='download' and choice['changed']:start(choice)
            elif op in ('plan','prepare') and STATE['stage']=='checked':
                choice=plan(body['components'])
                STATE.update(choice=choice)
                if op=='prepare' and (choice['changed'] or choice['removed']):start(choice)
            elif op in ('apply','rollback') and body.get('confirmed') is True:
                apply(op=='rollback',stop)
            else:raise ValueError('请重新检查更新')
            return describe()
        except InvalidSignature:return {'error':'签名无效，已拒绝更新'}
        except Exception:return {'error':'操作未完成。请检查发行通道、签名、网络或安装状态。'}

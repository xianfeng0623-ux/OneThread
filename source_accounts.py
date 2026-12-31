"""Windows user-scoped source accounts. Never pass session contents to the web UI or a model."""
from pathlib import Path
import json,sys,os,re,threading,time,asyncio
import win32crypt
ROOT=Path(__file__).resolve().parent
LIB=ROOT/'vendor/readers'
if str(LIB) not in sys.path:sys.path.append(str(LIB))
import install_layout
FILE=install_layout.DATA/'source-accounts.dpapi'
LOCK=threading.RLock()
ENTROPY=b'shiwen-sources-v1'
def settings():
    with LOCK:
        if not FILE.exists():return {}
        return json.loads(win32crypt.CryptUnprotectData(FILE.read_bytes(),ENTROPY,None,None,1)[1])
def save(d):
    with LOCK:
        data=win32crypt.CryptProtectData(json.dumps(d).encode(),'Shiwen sources',ENTROPY,None,None,1)
        FILE.parent.mkdir(exist_ok=True,parents=True)
        tmp=FILE.with_suffix('.tmp')
        tmp.write_bytes(data);tmp.replace(FILE)
def names(val):
    channels=[s.strip().lstrip('@').lower() for s in re.split(r'[,，\s]+',val.strip()) if s]
    if len(channels)>10 or any(not re.fullmatch(r'[a-z][a-z0-9_]{3,31}',s) for s in channels):
        raise ValueError('请输入最多 10 个公开频道用户名，用逗号隔开')
    return list(dict.fromkeys(channels))
FIELDS={'telegram':('apiId','apiHash','tgSession'),'youtube':('youtubeKey',),
        'reddit':('client','contact','secret','refresh')}
PROFILES=('personal','dedicated')

def _profile(cfg,mode):
    if mode=='personal':return cfg
    if mode=='dedicated':return cfg.get('dedicated',{})
    if mode=='public':return {}
    raise ValueError('请选择有效的读取身份')

def _configured(site,p):
    return {'telegram':bool(p.get('tgSession')),'youtube':bool(p.get('youtubeKey')),
            'reddit':bool(p.get('client') and p.get('contact'))}[site]

def _mode(cfg,site):
    chosen=cfg.get('modes',{}).get(site)
    if chosen is not None:return chosen
    if site=='reddit' and os.getenv('REDDIT_CONTACT') and (os.getenv('REDDIT_ACCESS_TOKEN') or os.getenv('REDDIT_REFRESH_TOKEN')):
        return 'legacy'
    if site=='youtube' and not cfg.get('youtubeKey') and os.getenv('YOUTUBE_API_KEY'):return 'legacy'
    return 'personal' if _configured(site,cfg) else 'public'

def _revision(cfg,site):
    return cfg.get('revisions',{}).get(site,0)

def _bump(cfg,site):
    cfg.setdefault('revisions',{})[site]=_revision(cfg,site)+1

def info():
    cfg=settings()
    profiles={}
    for site in FIELDS:
        profiles[site]=dict(mode=_mode(cfg,site),revision=_revision(cfg,site),
            ready={m:_configured(site,_profile(cfg,m)) for m in PROFILES})
        if site=='telegram':
            profiles[site]['app']={m:bool(_profile(cfg,m).get('apiId') and _profile(cfg,m).get('apiHash')) for m in PROFILES}
    import bili_profiles
    return {'bili':bili_profiles.describe(cfg),'channels':cfg.get('channels',[]),'tg':bool(cfg.get('tgSession')),'tgApp':bool(cfg.get('apiId') and cfg.get('apiHash')),
            'reddit':_configured('reddit',cfg),'youtube':_configured('youtube',cfg) or _mode(cfg,'youtube')=='legacy',
            'profiles':profiles}

def reader(site):
    """Issue only one site's selected credentials. An explicit mode never consults environment keys."""
    if site not in FIELDS:return {},'公开',None
    with LOCK:
        cfg=settings();mode=_mode(cfg,site)
        stamp=(FILE,_revision(cfg,site),mode)
        if mode=='legacy':
            return ({'youtubeKey':os.getenv('YOUTUBE_API_KEY')} if site=='youtube' else {}),'原环境配置',stamp
        p=_profile(cfg,mode)
        result={k:p[k] for k in FIELDS[site] if k in p}
        if site=='telegram':result['channels']=cfg.get('channels',[])
        if mode=='public':return result,'公开',stamp
        if not _configured(site,p):raise ValueError('请先完成所选身份的配置或登录，未切换至其他账号')
        label='个人' if mode=='personal' else '独立'
        return result,label+('会话' if site=='telegram' or result.get('refresh') else '应用'),stamp

def current(site,stamp):
    if stamp is None:return True
    with LOCK:
        cfg=settings()
        return stamp==(FILE,_revision(cfg,site),_mode(cfg,site))

def _update(p,data,fields):
    for k in fields:
        if k=='tgSession':continue
        value=data.get(k,'').strip()
        if not value:continue
        if len(value)>1600 or re.search(r'\s',value):raise ValueError('请检查账号配置格式')
        if k=='contact' and not re.fullmatch(r'[A-Za-z0-9_-]{3,30}',value):raise ValueError('Reddit 联系人请填用户名')
        if k=='apiId' and (not value.isdigit() or not 0<int(value)<2**31):raise ValueError('Telegram 应用编号无效')
        if k=='apiHash' and not re.fullmatch('[a-fA-F0-9]{32}',value):raise ValueError('Telegram 应用凭据格式无效')
        if k in ('apiId','apiHash') and p.get(k)!=value:p.pop('tgSession',None)
        if k=='client' and p.get(k)!=value:
            p.pop('secret',None);p.pop('refresh',None)
        p[k]=value
    if bool(p.get('apiId'))!=bool(p.get('apiHash')):raise ValueError('请同时填写 Telegram API ID 和 API Hash')

def change(data):
    with LOCK:
        cfg=settings()
        for site,fields in FIELDS.items():
            if any(data.get(k) for k in fields) or site=='telegram' and 'channels' in data:
                _update(cfg,data,fields);_bump(cfg,site)
        if 'channels' in data:cfg['channels']=names(data['channels'])
        save(cfg);return info()

def configure(data,remove=False):
    site=data.get('site');mode=data.get('mode')
    if site not in FIELDS or mode not in (*PROFILES,'public'):raise ValueError('请选择来源与身份')
    with LOCK:
        cfg=settings()
        if data.get('revision')!=_revision(cfg,site):raise ValueError('账号设置已变化，请重新打开后再操作')
        if mode=='dedicated':cfg.setdefault('dedicated',{})
        p=_profile(cfg,mode)
        if remove:
            if mode=='public':raise ValueError('公开方式没有可移除的账号')
            active=_mode(cfg,site)
            for k in FIELDS[site]:p.pop(k,None)
            if active==mode:
                cfg.setdefault('modes',{})[site]='public'
        else:
            if site=='telegram' and 'channels' in data:cfg['channels']=names(data['channels'])
            if mode!='public':
                _update(p,data,FIELDS[site])
                if not _configured(site,p) and not (site=='telegram' and p.get('apiId')):
                    raise ValueError('请先填写所选身份的应用配置')
            cfg.setdefault('modes',{})[site]=mode
        if site=='telegram' and _login:_login.cancel=True
        _bump(cfg,site);save(cfg);return info()

def clear(kind):
    with LOCK:
        return configure(dict(site=kind,mode='personal',revision=_revision(settings(),kind)),True)
# Adapted from moeacgx/telegram-agentcli tgcli/client.py (Apache-2.0).
# Use an app-scoped session, bounded connection retries and no ambient accounts.
def tg_client(cfg,session=''):
    from telethon import TelegramClient
    from telethon.sessions import StringSession
    kwargs={'device_model':'Shiwen desktop','connection_retries':1,'request_retries':1,'timeout':10,'flood_sleep_threshold':0}
    return TelegramClient(StringSession(session),int(cfg['apiId']),cfg['apiHash'],**kwargs)

# QR sign-in flow adapted from noexcs/telegram-cli tgcli/auth.py, Apache-2.0.
# User-initiated only. QR is rendered in the local settings dialog, never logged.
_login=None
class Login:
    def __init__(self,cfg,mode='personal',revision=None):
        self.cfg={k:cfg.get(k) for k in ('apiId','apiHash')}
        self.mode=mode;self.file=FILE;self.revision=_revision(cfg,'telegram') if revision is None else revision
        self.id=os.urandom(12).hex()
        self.result={'state':'正在连接 Telegram'}
        self.password=None
        self.cancel=False
        self.thread=threading.Thread(target=self.run,daemon=True)
        self.thread.start()
    def run(self):
        try:asyncio.run(asyncio.wait_for(self.auth(),165))
        except Exception:self.result={'state':'登录未完成，请检查账号、网络或重试','done':True}
    async def auth(self):
        import qrcode,io,base64
        from telethon import errors
        client=tg_client(self.cfg)
        try:
            await client.connect()
            qr=await client.qr_login()
            for _ in range(4):
                if self.cancel:return
                buf=io.BytesIO();qrcode.make(qr.url,box_size=5).save(buf,format='PNG')
                self.result={'state':'用 Telegram 设置中的设备扫码','image':base64.b64encode(buf.getvalue()).decode('ascii')}
                try:
                    await qr.wait(timeout=28);break
                except asyncio.TimeoutError:
                    if not self.cancel:await qr.recreate()
                except errors.SessionPasswordNeededError:
                    self.result={'state':'请在本机输入两步验证密码','password':True}
                    while not self.password and not self.cancel:await asyncio.sleep(.3)
                    if self.cancel:return
                    password=self.password;self.password=None
                    await client.sign_in(password=password);break
            else:raise TimeoutError()
            with LOCK:
                cfg=settings()
                profile=_profile(cfg,self.mode)
                if (not self.cancel and self.file==FILE and _revision(cfg,'telegram')==self.revision
                    and all(profile.get(k)==v for k,v in self.cfg.items())):
                    profile['tgSession']=client.session.save();_bump(cfg,'telegram');save(cfg)
                    self.result={'state':'已连接 Telegram','done':True}
                else:self.result={'state':'账号设置已变化，未保存登录','done':True}
        finally:
            self.password=None;await client.disconnect()
def command(body):
    global _login
    action=body['op']
    if action=='linuxdo-guest':
        import linuxdo_guest
        return linuxdo_guest.open_guest()
    if action=='bili' or action.startswith('bili-'):
        import bili_profiles
        return bili_profiles.command(body)
    if action=='origin':
        import bili_profiles
        from bili_origin import open_original
        stamp,auth=bili_profiles.resolve()
        return open_original(body.get('url'),stamp[2],auth,lambda:bili_profiles.current(stamp))
    if action=='state':return info()
    if action in ('profile','remove-profile'):return configure(body,action=='remove-profile')
    if action=='save':
        with LOCK:
            if settings().get('modes'):raise ValueError('已启用分平台身份，请重新打开新版设置')
            return change(body)
    if action=='clear':
        if body.get('site')=='telegram' and _login:_login.cancel=True
        return clear(body.get('site'))
    with LOCK:
        if action=='tg-start':
            cfg=settings();mode=body.get('mode','personal');revision=_revision(cfg,'telegram')
            if mode not in PROFILES or body.get('revision',revision)!=revision or (cfg.get('modes',{}).get('telegram',mode)!=mode):
                raise ValueError('账号设置已变化，请重新选择')
            p=_profile(cfg,mode)
            if not p.get('apiId') or not p.get('apiHash'):raise ValueError('请先在本机保存 Telegram 应用信息')
            if _login:_login.cancel=True
            _login=Login(p,mode,revision)
            return dict(_login.result,loginId=_login.id)
        if _login and action.startswith('tg-'):
            if _login.file!=FILE or _login.cancel or body.get('loginId')!=_login.id:raise ValueError('扫码会话已结束')
            if action=='tg-cancel':
                _login.cancel=True;_login=None;return {'done':True}
            if action=='tg-verify' and _login.result.get('password'):_login.password=body.get('password','')
            return _login.result
    raise ValueError('会话已结束')


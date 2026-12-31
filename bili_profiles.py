"""Per-space Bilibili identities. Login is an explicit, revocable desktop action."""
import base64
import io
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import time
import source_accounts as store
import knowledge_spaces

BASE=Path(__file__).resolve().parent
import install_layout
HOME=install_layout.COLLECTOR
SITE='bilibili'
LABELS={'legacy':'个人采集器','public':'公开','personal':'个人会话','dedicated':'独立会话'}
_challenge=None

def describe(cfg):
    available=not install_layout.RELEASE and knowledge_spaces.allowed('collector')
    mode=cfg.get('biliMode','legacy' if available else 'public')
    if install_layout.RELEASE and mode=='legacy':mode='public'
    return dict(mode=mode,revision=store._revision(cfg,SITE),legacy=available,
                feed=bool(cfg.get('biliFeed') and mode in store.PROFILES),
                ready={m:bool(cfg.get('biliProfiles',{}).get(m)) for m in store.PROFILES})

def resolve(feed=False):
    with store.LOCK:
        cfg=store.settings()
        info=describe(cfg)
        mode=info['mode']
        if feed and not info['feed']:mode='public'
        if mode=='legacy' and not info['legacy']:raise ValueError('该空间未授权个人采集器')
        if mode not in LABELS:raise ValueError('请重新选择 B 站身份')
        auth=cfg.get('biliProfiles',{}).get(mode) if mode in store.PROFILES else None
        if mode in store.PROFILES and not auth:raise ValueError('请先扫码登录所选 B 站账号')
        return (store.FILE,info['revision'],mode),auth

def current(stamp,feed=False):
    try:return resolve(feed)[0]==stamp
    except Exception:return False

def minimal_env():
    return {k:v for k,v in os.environ.items() if k.upper() in {
        'PATH','PATHEXT','SYSTEMROOT','WINDIR','USERPROFILE','LOCALAPPDATA','APPDATA',
        'QIANXUN_DESKTOP','HOMEDRIVE','HOMEPATH','TEMP','TMP','LANG','SYSTEMDRIVE','PROGRAMDATA'}}

class Failure(Exception):pass

def sdk(action,params=None,auth=None,state=None,media=None,timeout=20):
    node=install_layout.node()
    if not node:raise Failure('MISSING_INSTALLATION')
    body=dict(action=action,params=params or {},auth=auth,state=state,media=media)
    try:
        p=subprocess.run([node,str(BASE/'bili_session.mjs')],input=json.dumps(body).encode(),
                         env=minimal_env(),timeout=timeout,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),
                         cwd=BASE,capture_output=True)
        result=json.loads(p.stdout)
        if p.returncode or not isinstance(result,dict):raise Failure('CLI_ERROR')
    except subprocess.TimeoutExpired:raise Failure('TIMEOUT') from None
    except (OSError,ValueError):raise Failure('CLI_ERROR') from None
    if not isinstance(result.get('data'),dict):
        code=str(result.get('error',''))
        raise Failure(code if re.fullmatch('[A-Z_]{2,40}',code) else 'UPSTREAM')
    return result['data']

def command(d):
    global _challenge
    op=d['op']
    if op=='bili':
        stamp,auth=resolve()
        if stamp[2]=='legacy':
            from bili_origin import status
            result=status()
        elif not auth:return dict(authenticated=False,public=True)
        else:
            try:result=sdk('check',auth=auth)
            except Failure as err:
                return dict(error='登录已失效，请重新扫码' if str(err)=='AUTH_REQUIRED' else '暂时无法核对登录，请检查网络和本机组件')
        if not current(stamp):raise ValueError('身份已变化，请重新核对')
        return result
    with store.LOCK:
        cfg=store.settings()
        profile=describe(cfg)
        mode=d.get('mode')
        if d.get('revision')!=profile['revision']:raise ValueError('B 站设置已变化，请重新打开')
        if mode not in LABELS or mode=='legacy' and not profile['legacy']:raise ValueError('此身份不可用')
        if op=='bili-profile':
            if mode in store.PROFILES and not profile['ready'][mode]:raise ValueError('请先扫码登录此身份')
            if d.get('feed') is True and mode not in store.PROFILES:raise ValueError('请先选择已登录的账号')
            cfg.update(biliMode=mode,biliFeed=d.get('feed') is True)
        elif op=='bili-remove':
            if mode not in store.PROFILES:raise ValueError('此身份不能移除')
            cfg.get('biliProfiles',{}).pop(mode,None)
            if profile['mode']==mode:cfg.update(biliMode='public',biliFeed=False)
        elif op=='bili-start' and mode in store.PROFILES:
            _challenge=dict(id=secrets.token_hex(16),file=store.FILE,mode=mode,revision=profile['revision'],busy=True)
        elif op in ('bili-poll','bili-cancel'):
            c=_challenge
            if not c or (store.FILE,mode,profile['revision'],d.get('loginId'))!=(c['file'],c['mode'],c['revision'],c['id']):
                raise ValueError('本次扫码已结束')
            if op=='bili-cancel':
                _challenge=None
                return dict(done=True)
            if c['busy'] or time.monotonic()<c.get('after',0):return dict(status='waiting')
            c['busy']=True
        else:raise ValueError('请重新打开 B 站设置')
        if op in ('bili-profile','bili-remove'):
            _challenge=None
            store._bump(cfg,SITE);store.save(cfg)
            return store.info()
        request=_challenge
    # No network waits inside the account lock. Recheck space, revision and challenge at commit.
    try:
        if op=='bili-start':
            import qrcode
            qr=sdk('generate')
            image=io.BytesIO()
            qrcode.make(qr['url'],box_size=5).save(image,format='PNG')
            result=dict(loginId=request['id'],image='data:image/png;base64,'+base64.b64encode(image.getvalue()).decode())
        else:
            poll=sdk('poll',request['qr'])
            result=dict(status=poll['status'])
    except Exception:
        with store.LOCK:
            if request is _challenge:_challenge=None
        raise ValueError('B 站扫码未完成，请检查网络和登录组件后重试') from None
    with store.LOCK:
        cfg=store.settings()
        if request is not _challenge or store.FILE!=request['file'] or store._revision(cfg,SITE)!=request['revision']:
            raise ValueError('身份已变化，未保存本次登录')
        request.update(busy=False,after=time.monotonic()+2)
        if op=='bili-start':request['qr']=qr
        elif result['status']=='success':
            _challenge=None
            cfg.setdefault('biliProfiles',{})[mode]=poll['credentials']
            # Replacing an account never silently carries over a prior feed grant.
            if profile['mode']==mode:cfg['biliFeed']=False
            store._bump(cfg,SITE);store.save(cfg)
            result['profile']=describe(cfg)
        elif result['status']=='expired':_challenge=None
        return result

def worker_payload(stamp):
    fresh,auth=resolve()
    if fresh!=stamp or stamp[2]=='legacy':raise InterruptedError()
    return dict(auth=auth,state=str(stamp[0].parent/'bili-traffic'/stamp[2]))

def collect(op,args,folder,stamp):
    data=dict(worker_payload(stamp),op=op,args=args)
    try:
        proc=subprocess.run([str(install_layout.collector_python()),'-B','-X','utf8',str(BASE/'bili_worker.py')],
            input=json.dumps(data).encode(),cwd=folder,capture_output=True,timeout=98,
            env=dict(minimal_env(),CN_DATA=str(folder)),creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        result=json.loads(proc.stdout)
    except subprocess.TimeoutExpired:return {},[],'TIMEOUT'
    except (OSError,ValueError):return {},[],'CLI_ERROR'
    if not current(stamp):raise InterruptedError()
    return result['meta'],result['rows'],result['error']

def homepage_cards(page):
    """Extract visible video titles only. Never inspect account menus, script data or history."""
    from html.parser import HTMLParser
    class Cards(HTMLParser):
        def __init__(self):
            super().__init__()
            self.cards={}
            self.link=''
            self.skip=None
        def handle_starttag(self,tag,attrs):
            if self.skip:return
            if tag in ('script','style','template','noscript'):
                self.skip=tag
                return
            values=dict(attrs)
            if tag=='a':
                found=re.fullmatch(r'(?:(?:https:)?//(?:www\.)?bilibili\.com)?/video/(BV[A-Za-z0-9]{10})/?(?:[?#].*)?',values.get('href') or '')
                self.link=found[1] if found else ''
                self.title=values.get('title') or ''
                self.text=''
            elif tag=='img' and self.link and not self.title:self.title=values.get('alt') or ''
        def handle_data(self,data):
            if not self.skip and self.link:self.text+=data[:250]
        def handle_endtag(self,tag):
            if self.skip:
                if tag==self.skip:self.skip=None
                return
            if tag!='a' or not self.link:return
            title=' '.join((self.title.strip() or self.text).split())[:180]
            if title and not re.fullmatch(r'[\d\s.:万亿]+',title):
                if self.link not in self.cards or self.title:self.cards[self.link]=title
            self.link=''
    parser=Cards()
    parser.feed(page)
    return [dict(bvid=bv,title=title) for bv,title in list(parser.cards.items())[:30]]

def feed(auth,bv,valid):
    """Opt-in read of one ordinary homepage or a related list. Never play a video."""
    from urllib.request import Request,build_opener,HTTPRedirectHandler
    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self,*args):return None
    if bv and not re.fullmatch('BV[A-Za-z0-9]{10}',bv):raise ValueError('无效视频编号')
    if not valid():raise InterruptedError
    sdk('check',auth=auth)
    if not valid():raise InterruptedError
    url='https://api.bilibili.com/x/web-interface/archive/related?bvid='+bv if bv else 'https://www.bilibili.com/'
    req=Request(url,headers={'Cookie':'SESSDATA='+auth['sessdata'],'User-Agent':'Mozilla/5.0 OneThread/1.0',
                             'Referer':'https://www.bilibili.com/'})
    with build_opener(NoRedirect).open(req,timeout=14) as response:raw=response.read(3500000)
    if bv:
        data=json.loads(raw)
        if data.get('code')==-101:raise Failure('AUTH_REQUIRED')
        if data.get('code')!=0:raise Failure('UPSTREAM')
        return data['data']
    cards=homepage_cards(raw.decode('utf8','replace'))
    if not cards:raise Failure('UNAVAILABLE')
    return cards

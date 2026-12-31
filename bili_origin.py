"""Open a Bilibili citation with the local collector's existing login, in an ephemeral Edge context."""
import json, os, re, subprocess, sys, time
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
import install_layout
HOME=install_layout.COLLECTOR
def destination(value):
    if not isinstance(value,str) or len(value)>640:raise ValueError('原片地址无效')
    u=urlsplit(value)
    found=re.fullmatch(r'/video/(BV[a-zA-Z0-9]{10})/?',u.path)
    if u.scheme!='https' or u.netloc not in ('www.bilibili.com','bilibili.com') or not found:
        raise ValueError('只支持 B 站原片、分 P、时间点和评论')
    args=parse_qs(u.query)
    fragment=u.fragment
    if fragment and not re.fullmatch(r'reply[0-9]{1,24}',fragment):raise ValueError('评论定位无效')
    parts=[]
    for k in ('p','t'):
        if k not in args:continue
        val=args[k][0]
        if not re.fullmatch(r'[0-9]{1,8}(?:\.\d{1,4})?',val):raise ValueError('时间点或分 P 无效')
        parts.append(k+'='+str(int(float(val))))
    return 'https://www.bilibili.com/video/'+found[1]+'/'+('?'+'&'.join(parts) if parts else '')+('#'+fragment if fragment else '')
def status():
    sys.path.insert(0,str(HOME))
    try:
        import bili_reader
        return bili_reader.status()
    finally:sys.path.pop(0)
def open_original(url,mode='legacy',auth=None,current=lambda:True):
    url=destination(url)
    # Nothing sensitive goes to the browser frontend, subprocess arguments, or on-disk browser profiles.
    exe=install_layout.collector_python(True)
    worker=subprocess.Popen([str(exe),'-B','-X','utf8',str(Path(__file__).resolve()),url],
        cwd=install_layout.ROOT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    with worker.stdin:worker.stdin.write(json.dumps(dict(mode=mode,session=(auth or {}).get('sessdata'))).encode())
    deadline=time.monotonic()+28
    while time.monotonic()<deadline:
        if not current():
            worker.terminate()
            return {'error':'B 站身份已变更，请重新打开原片。'}
        result=worker.poll()
        if result is not None:
            if result==0:return {'opened':True}
            return {'error':{3:'B 站登录已失效，请重新扫码。',4:'B 站暂时无法确认登录，未用访客模式打开。'}.get(result,'原片窗口启动失败，请检查 Edge 和网络。')}
        marker=install_layout.DATA/('origin-'+str(worker.pid)+'.ok')
        if marker.exists():
            marker.unlink(missing_ok=True)
            return {'opened':True}
        time.sleep(.15)
    worker.terminate()
    return {'error':'打开原片超时，请检查网络连接。'}
def browse(value,headless=False,mode='legacy',session=None):
    from playwright.sync_api import sync_playwright
    url=destination(value)
    file=HOME/'connectors/private/bili.local.json'
    if mode=='legacy':
        if not file.is_file():return 3
        session=json.loads(file.read_text('utf-8-sig')).get('sessdata')
    if mode not in ('public','personal','dedicated','legacy'):return 3
    if mode!='public' and not session:return 3
    with sync_playwright() as driver:
        browser=driver.chromium.launch(channel='msedge',headless=headless,args=['--no-first-run','--no-default-browser-check','--disable-background-networking','--disable-sync'])
        try:
            ctx=browser.new_context(locale='zh-CN',no_viewport=True,accept_downloads=False)
            if mode!='public':
                ctx.add_cookies([dict(name='SESSDATA',value=session,domain='.bilibili.com',path='/',secure=True,httpOnly=True,sameSite='Lax')])
                res=ctx.request.get('https://api.bilibili.com/x/web-interface/nav',headers={'Referer':'https://www.bilibili.com/'},max_redirects=0,timeout=11000)
                if not res.ok:return 4
                state=res.json()
                if state.get('code')==-101:return 3
                if (state.get('data') or {}).get('isLogin') is not True:return 4
            if headless:return 0
            page=ctx.new_page()
            page.goto(url,wait_until='commit',timeout=11000)
            marker=install_layout.DATA/('origin-'+str(os.getpid())+'.ok')
            marker.touch()
            while browser.is_connected() and ctx.pages:
                try:ctx.pages[0].wait_for_timeout(1000)
                except Exception:
                    if not browser.is_connected():break
            marker.unlink(missing_ok=True)
            return 0
        finally:browser.close()
if __name__=='__main__':
    try:result=browse(sys.argv[1],**json.load(sys.stdin))
    except Exception:result=4
    sys.exit(result)


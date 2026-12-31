"""Opt-in, transient LINUX DO guest reader. The user completes any site checks."""
import queue
import re
import threading
import time
from concurrent.futures import Future, TimeoutError
from urllib.parse import urlencode, urlsplit

ORIGIN='https://linux.do'
NOTICE='LINUX DO 访问受限，请到「平台账号与原片窗口」打开访客窗口，手动完成验证后重试。'
_gate=threading.Lock()
_session=None


class GuestUnavailable(Exception):
    pass


def endpoint(url,params):
    if not url.startswith(ORIGIN+'/'):raise ValueError
    path=url[len(ORIGIN):]
    if path=='/search.json' and set(params)=={'q'}:
        return path+'?'+urlencode(params)
    if params or not re.fullmatch(r'/(?:latest|t/[1-9]\d*(?:/[1-9]\d*)?|c/(?:[\w-]+/){0,6}[1-9]\d*)\.json',path):
        raise ValueError
    return path


def open_guest():
    global _session
    import knowledge_spaces as spaces
    if not spaces.allowed('collector'):return {'error':'当前空间未授权平台采集'}
    with _gate:
        if _session is None:
            _session=Guest()
            threading.Thread(target=_session.run,daemon=True,name='linuxdo-guest').start()
        guest=_session
    try:return guest.ready.result(18)
    except TimeoutError:return {'error':'访客窗口尚未就绪，请稍后重试。'}


def read(url,params):
    with _gate:guest=_session
    if guest is None:return None
    result=Future()
    try:
        guest.requests.put_nowait((time.monotonic()+12,endpoint(url,params),result))
        return result.result(15)
    except (queue.Full,TimeoutError):
        result.cancel()
        raise GuestUnavailable('LINUX DO 访客窗口繁忙或已关闭，请稍后重试。') from None


def fetch(page,path):
    if urlsplit(page.url).netloc!='linux.do':raise GuestUnavailable(NOTICE)
    # No login, profile reuse, external requests, token extraction or challenge automation.
    value=page.evaluate("""async path=>{
        if(location.origin!=='https://linux.do')return null;
        const response=await fetch(path,{mode:'same-origin',cache:'no-store',
            headers:{Accept:'application/json'},signal:AbortSignal.timeout(10000)});
        if(response.status===429)return 429;
        if(!response.ok||!response.headers.get('content-type')?.includes('application/json')
           ||response.headers.get('x-discourse-username')||response.headers.get('x-current-username'))return null;
        const reader=response.body.getReader(), decoder=new TextDecoder();
        let bytes=0, text='';
        for(;;){
            const {value,done}=await reader.read();
            if(done)break;
            bytes+=value.length;
            if(bytes>6000000){await reader.cancel();return null}
            text+=decoder.decode(value,{stream:true});
        }
        return JSON.parse(text+decoder.decode());
    }""",path)
    if value==429:raise GuestUnavailable('LINUX DO 访问频率受限，请稍后再试。')
    if not isinstance(value,dict):raise GuestUnavailable(NOTICE)
    return value


class Guest:
    def __init__(self):
        self.ready=Future()
        self.requests=queue.Queue(maxsize=5)

    def run(self):
        global _session
        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as driver:
                browser=driver.chromium.launch(channel='msedge',headless=False)
                ctx=browser.new_context(locale='zh-CN',no_viewport=True,accept_downloads=False)
                page=ctx.new_page()
                page.goto(ORIGIN+'/',wait_until='commit',timeout=13000)
                self.ready.set_result(dict(message='已打开临时访客窗口。完成站点验证后保持窗口开启，再使用 LINUX DO 搜索。'))
                while not page.is_closed():
                    page.wait_for_timeout(125)
                    try:deadline,path,result=self.requests.get_nowait()
                    except queue.Empty:continue
                    if not result.set_running_or_notify_cancel():continue
                    try:
                        if time.monotonic()>deadline or page.is_closed():raise GuestUnavailable(NOTICE)
                        if any(c['name']=='_t' for c in ctx.cookies([ORIGIN])):
                            raise GuestUnavailable('仅支持访客公开读取，请关闭已登录窗口后重新打开。')
                        result.set_result(fetch(page,path))
                    except GuestUnavailable as exc:result.set_exception(exc)
                    except Exception:result.set_exception(GuestUnavailable(NOTICE))
                browser.close()
        except Exception:
            if not self.ready.done():self.ready.set_result({'error':'无法打开 LINUX DO 访客窗口，请检查 Edge 和网络。'})
        finally:
            with _gate:
                if _session is self:_session=None
            while not self.requests.empty():
                future=self.requests.get_nowait()[2]
                if future.set_running_or_notify_cancel():future.set_exception(GuestUnavailable(NOTICE))

"""Exercise the actual HTTP handler and first-use flow on an empty, temporary desktop."""
from pathlib import Path
import json,subprocess,sys,tempfile,unittest
from playwright.sync_api import sync_playwright


class DesktopPreview(unittest.TestCase):
    def test_isolated_launch_and_reload(self):
        self.check_launch(False)

    def test_user_edition_first_run(self):
        self.check_launch(True)

    def check_launch(self,release):
        with tempfile.TemporaryDirectory() as tmp:
            # A fresh Python process mirrors desktop.py and contains module-level path changes.
            source="""
from pathlib import Path
import threading,sys,time,json,os
release=sys.argv[2]=='1'
if release:
    os.environ.update(LOCALAPPDATA=sys.argv[1],QIANXUN_DESKTOP='1')
    import qianxun
import desktop,knowledge_spaces as spaces,agent_models as models,model_bridge as model,source_accounts,build
import tray
if release:
    assert spaces.BASE==Path(sys.argv[1])/'OneThread'/'data'
    spaces.HOME['port']=0
else:
    spaces.PREVIEW['port']=0
    spaces.BASE=Path(sys.argv[1])/'runtime'
    spaces.REGISTRY=spaces.BASE/'spaces.sqlite'
tray.Tray.start=lambda self:False
sys.argv=['qianxun.py','--serve'] if release else ['desktop.py','--space=preview','--serve']
create=desktop.http.server.ThreadingHTTPServer
def listen(addr,handler):
    srv=create(addr,handler)
    desktop.PORT=srv.server_port
    desktop.HOST=f'127.0.0.1:{desktop.PORT}'
    desktop.BASE='http://'+desktop.HOST
    return srv
desktop.http.server.ThreadingHTTPServer=listen
def report():
    for _ in range(600):
        if desktop.research:
            assert spaces.preview!=release and spaces.active==(spaces.HOME if release else spaces.PREVIEW)
            if release:assert not models.load()['providers']
            assert not spaces.allowed('collector')
            assert not spaces.REGISTRY.parent.parent.joinpath('spaces.sqlite').exists()
            assert all(v.parent==spaces.runtime for v in (models.FILE,models.LEGACY,model.LEDGER,build.DB,source_accounts.FILE))
            assert spaces.runtime.is_relative_to(spaces.BASE)
            assert not build.snapshot()
            assert not desktop.research.engine.jobs
            # Run the real planner against the loopback fixture. Stop before any platform access.
            engine=desktop.research.engine
            def offline_collect(j,b):
                engine.signal(j,b,'等待核对原文')
                for _ in range(1200):
                    if not engine.still(j,b) or engine.exit.is_set():break
                    time.sleep(.05)
                raise InterruptedError
            engine.collect=offline_collect
            assert not desktop.research.engine.prefs.get('ai')
            child=spaces.register('独立课题')
            assert spaces.lookup(child['id'])['port'] in spaces.ports()
            assert spaces.entry_key(child['id'])==('' if release else 'preview_')+child['id']
            try:spaces.lookup('personal')
            except ValueError:pass
            else:raise AssertionError('must not switch to personal')
            print(json.dumps(dict(url=desktop.BASE)),flush=True)
            sys.stdin.readline()
            desktop.shutdown()
            return
        time.sleep(.05)
    desktop.shutdown()
def guard():
    try:report()
    finally:desktop.shutdown()
threading.Thread(target=guard,daemon=True).start()
qianxun.main() if release else desktop.start()
"""
            if release:
                from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
                from threading import Thread
                requests=[]
                class Models(BaseHTTPRequestHandler):
                    def log_message(self,*args):pass
                    def do_POST(self):
                        body=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                        requests.append((self.path,body.get('model')))
                        routes=[dict(label=x,query=x,why='核对来源') for x in
                                ['默认音频输出设备','HDMI 显示器扬声器','显卡音频驱动']]
                        self.send_response(200)
                        self.send_header('Content-Type','application/json')
                        self.end_headers()
                        self.wfile.write(json.dumps(dict(choices=[dict(message=dict(
                            role='assistant',content=json.dumps(dict(routes=routes))),finish_reason='stop')])).encode())
                    def do_GET(self):
                        requests.append((self.path,self.headers.get('Authorization')))
                        self.send_response(200)
                        self.end_headers()
                        self.wfile.write(b'{"data":[{"id":"example-second"},{"id":"other"},{"id":"example-first"}]}')
                service=ThreadingHTTPServer(('127.0.0.1',0),Models)
                self.addCleanup(service.server_close)
                Thread(target=service.serve_forever,daemon=True).start()
                self.addCleanup(service.shutdown)
            with subprocess.Popen([sys.executable,'-X','utf8','-B','-c',source,tmp,str(int(release))],cwd=Path(__file__).parent,
                                  stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                                  text=True,encoding='utf-8',creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)) as process:
                try:
                    line=process.stdout.readline()
                    if not line:self.fail(process.stderr.read())
                    url=json.loads(line)['url']
                    with sync_playwright() as pw:
                        browser=pw.chromium.launch(channel='msedge',headless=True,args=['--disable-background-networking'])
                        try:
                            page=browser.new_page(viewport={'width':1200,'height':780})
                            errors=[]
                            page.set_default_timeout(9000)
                            page.on('pageerror',lambda exc:errors.append(str(exc)))
                            page.route('**/*',lambda r:r.continue_() if r.request.url.startswith(url+'/') else r.abort())
                            with page.expect_response(lambda r:r.url==url+'/research') as first:
                                page.goto(url+'/')
                            self.assertEqual(first.value.status,200)
                            self.assertEqual(page.locator('#side .navitem span').all_text_contents(),['今日','探索','知识库','研究','设置'])
                            self.assertEqual(page.get_attribute('body','data-page'),'home')
                            page.wait_for_selector('#thread-intro',state='detached')
                            page.wait_for_selector('dialog[open] [data-a=real-start]')
                            self.assertTrue(page.locator('dialog[open] [data-a=pro-start]').is_visible())
                            page.click('dialog[open] [data-a=real-start]')
                            page.wait_for_selector('dialog[open] [data-a=guide-key]')
                            page.keyboard.press('Escape')
                            page.check('.start-corner [data-skip-home]')
                            page.click('.start-corner [data-a=choose-mode]')
                            page.click('dialog[open] [data-a=pro-start]')
                            self.assertFalse(page.locator('.start-corner').count())
                            def practice(position):
                                page.locator('#side .navitem',has_text='设置').first.click()
                                page.click('[data-a=qx-guide]')
                                page.click('dialog[open] [data-a=walk-start][data-id="'+position+'"]')
                            practice('0')
                            def step(i):
                                page.wait_for_selector('#walk-coach[data-step="'+str(i)+'"]')
                            def take(i):
                                step(i)
                                page.locator('.walk-focus').first.click()
                            take(0)
                            step(1)
                            page.click('[data-a=walk-exit]')
                            practice('resume')
                            for i in range(1,5):take(i)
                            step(5)
                            page.click('[data-a=walk-answer][data-id=broken]')
                            self.assertIn('硬件',page.inner_text('#walk-feedback'))
                            page.click('[data-a=walk-answer][data-id=output]')
                            take(6)
                            take(7)
                            step(8)
                            page.fill('#star-find','播放')
                            page.locator('#constellations [data-a=fly]',has_text='默认播放设备').first.click()
                            for i in range(9,17):take(i)
                            step(17)
                            for value in ['demo-chat','demo-reasoner']:
                                page.check('#catalog-options input[value='+value+']')
                            step(18)
                            page.select_option('[name=initialModel]','demo-reasoner')
                            take(19)
                            step(20)
                            page.click('#live-options input[value=discourse]')
                            step(21)
                            page.click('[data-a=walk-finish][data-id=day]')
                            self.assertFalse(errors)
                            page.reload()
                            page.wait_for_timeout(1850)
                            self.assertFalse(page.locator('.case-tour').is_visible())
                            self.assertEqual(page.get_attribute('body','data-page'),'day')
                            page.click('[data-a=demo-sky][data-id=path]')
                            page.wait_for_selector('.path-name')
                            self.assertEqual(page.locator('#sky .seg,#sky [data-a=space]').count(),0)
                            page.click('.path-name')
                            self.assertIn('虚构示例',page.inner_text('#dialog'))
                            page.click('#dialog [data-a=demo-sky][data-id=area]')
                            page.wait_for_selector('.cloud-core')
                            self.assertEqual(page.locator('#sky .seg,#sky [data-a=space],.cloud-label').count(),0)
                            self.assertIn('虚构示例',page.inner_text('#sky header'))
                            page.click('#sky [data-a=demo-sky][data-id=exit]')
                            page.wait_for_selector('.demo-empty')
                            self.assertNotIn('示例 · 滚轮',page.inner_text('#sky header'))
                            for label in ['探索','知识库','研究','设置','今日']:
                                page.locator('#side .navitem',has_text=label).first.click()
                                page.wait_for_timeout(140)
                            self.assertFalse(errors)
                            identity=page.evaluate("fetch('/revision').then(r=>r.json())")
                            self.assertEqual(identity['space'],'home' if release else 'preview')
                            self.assertEqual(identity['system']['jobs'],0)
                            self.assertTrue(identity['system']['synced'])
                            if release:
                                calls=[]
                                page.on('request',lambda r:calls.append(r.url) if r.url.startswith((url+'/model','https://example.invalid')) else None)
                                def models_panel():
                                    page.locator('#side .navitem',has_text='设置').first.click()
                                    page.click('[data-a=pref][data-id=models]')
                                models_panel()
                                page.wait_for_selector('#first-model [data-a=provider-edit]')
                                page.click('[data-a=qx-guide]')
                                page.click('dialog[open] [data-a=real-start]')
                                page.click('dialog[open] [data-a=guide-key]')
                                form=page.locator('#agent-provider')
                                form.locator('[name=label]').fill('测试网关')
                                form.locator('[name=base]').fill(f'http://127.0.0.1:{service.server_port}/v1')
                                form.locator('[name=secret]').fill('fixture-only')
                                form.locator('[name=models]').fill('example-first')
                                self.assertEqual(requests,[])
                                form.locator('#catalog-fetch').click()
                                form.locator('#catalog-options label').first.wait_for()
                                self.assertTrue(form.locator('#catalog-options input[value=example-first]').is_checked())
                                form.locator('input[type=search]').fill('second')
                                self.assertEqual(form.locator('#catalog-options input').count(),1)
                                form.locator('#catalog-options input').check()
                                self.assertEqual(form.locator('[name=models]').input_value(),'example-first\nexample-second')
                                form.locator('[name=initialModel]').select_option('example-second')
                                form.locator('[type=submit]').click()
                                selector='[data-agent=default] .model-select'
                                page.wait_for_selector('#guide-prompt')
                                page.wait_for_selector('#mind-start input')
                                page.reload()
                                models_panel()
                                page.wait_for_selector(selector)
                                self.assertIn('example-second',page.inner_text(selector+' option:checked'))
                                self.assertEqual(requests,[('/v1/models','Bearer fixture-only')])
                                self.assertEqual(page.locator(selector+' option').count(),2)
                                self.assertFalse(calls)
                                self.guide_study(page,url)
                                self.assertIn(('/v1/chat/completions','example-second'),requests)
                                self.assertFalse(errors)
                        finally:browser.close()
                finally:
                    try:out,err=process.communicate('\n',timeout=10)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        raise
                self.assertEqual(process.returncode,0,err)

    def guide_study(self,page,url):
        import os
        def capture(name,selector):
            if os.getenv('OT_CAPTURE_GUIDE')=='1':
                dest=Path('.work')/(name+'.png')
                page.wait_for_timeout(400)
                page.locator(selector).first.screenshot(path=dest)
        launches=[]
        def watch(request):
            if request.url==url+'/research' and request.method=='POST':
                data=request.post_data_json
                if data['op']=='launch':launches.append(data)
        page.on('request',watch)
        page.on('dialog',lambda d:d.accept())
        page.click('[data-a=qx-guide]')
        page.click('dialog[open] [data-a=real-start]')
        page.click('dialog[open] [data-a=guide-question]')
        page.wait_for_selector('#guide-prompt')
        self.assertEqual(page.locator('#real-question').count(),0)
        page.fill('#mind-start input','笔记本连接显示器后，为什么没有声音？')
        page.fill('.study-cap input','15')
        capture('guide-start','.mindIntro')
        page.fill('.study-cap input','')
        page.click('#research-setup [data-a=study-budget]')
        page.click('dialog[open] [data-a=budget-models]')
        page.click('dialog[open] [data-a=budget-edit][data-id=default]')
        page.wait_for_selector('#model-cap [name=studyMoney]')
        page.keyboard.press('Escape')
        page.click('#real-guide [data-a=guide-question]')
        page.click('#research-setup [data-a=study-budget]')
        page.click('dialog[open] [data-a=qx-config]')
        page.wait_for_selector('#qx-limit')
        page.keyboard.press('Escape')
        self.assertIn('显示器',page.input_value('#mind-start input'))
        page.click('#mind-start button.primary')
        page.wait_for_selector('#real-guide [data-a=guide-path]')
        self.assertEqual(len(launches),1)
        self.assertNotIn('guideCalls',launches[0])
        self.assertNotIn('studyCalls',launches[0])
        self.assertNotIn('fromChat',launches[0])
        self.assertFalse(launches[0]['track'])
        page.locator('#real-guide small',has_text='等待核对原文').wait_for(timeout=40000)
        page.click('#live-controls [data-a=study-budget]')
        page.wait_for_selector('dialog[open] [data-a=study-policy]')
        capture('guide-budget','#dialog')
        page.click('dialog[open] [data-a=study-policy]')
        page.wait_for_selector('#policy-form')
        for key in ('calls','until','quiet'):
            self.assertEqual(page.input_value('#policy-form [name='+key+']'),'')
        page.click('#policy-form [data-a=back]')
        page.click('dialog[open] [data-a=close]')
        page.click('#real-guide [data-a=guide-path]')
        page.wait_for_selector('#sky')
        page.locator('#sky .path-name',has_text='默认音频').first.wait_for()
        page.locator('#sky .path-name',has_text='显卡').first.wait_for()
        page.click('#real-guide [data-a=guide-pause]')
        page.wait_for_selector('#real-guide [data-a=guide-library]')
        page.click('#real-guide [data-a=study-budget]')
        page.click('dialog[open] [data-a=study-policy]')
        page.fill('#policy-form [name=calls]','15')
        page.click('#policy-form button.primary')
        page.wait_for_selector('dialog[open] [data-a=job-resume]')
        page.click('dialog[open] [data-a=close]')
        page.wait_for_selector('#real-guide [data-a=guide-library]')
        self.assertIn('3 条路线',page.inner_text('#real-guide'))
        if os.getenv('OT_CAPTURE_GUIDE')=='1':page.wait_for_timeout(3200)
        capture('guide-path','body')
        page.click('#real-guide [data-a=guide-library]')
        page.click('#real-guide [data-a=guide-today]')
        page.click('#real-guide [data-a=guide-finish]')
        self.assertEqual(page.locator('#real-guide').count(),0)
        self.assertEqual(len(launches),1)

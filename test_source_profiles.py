"""Exercise offline identity changes using disposable per-space encrypted stores."""
import asyncio
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch,AsyncMock,Mock
from types import SimpleNamespace

import build
import live_sources
import source_accounts as accounts
import open_readers
import platform_log
from test_conversations_ui import sync_playwright


class SourceProfiles(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        for p in (patch.object(accounts,'FILE',self.root/'accounts.dpapi'),
                  patch.dict(os.environ,YOUTUBE_API_KEY='',REDDIT_CONTACT='',REDDIT_REFRESH_TOKEN=''),
                  patch.object(accounts,'_login',None)):
            p.start();self.addCleanup(p.stop)
        self.reader=live_sources.Collector(self.root/'reader')
        self.reader.journal=platform_log.Journal(self.root/'journal.sqlite')

    def configure(self,site,mode,**fields):
        rev=accounts.info()['profiles'][site]['revision']
        return accounts.command(dict(op='profile',site=site,mode=mode,revision=rev,**fields))

    def fetch(self,site,**fields):
        return self.reader.fetch(site,'fixture',dict(sites=[site],**fields),lambda:True,lambda _:None)

    def test_isolated_scopes_and_legacy(self):
        accounts.change(dict(youtubeKey='old-youtube',contact='old_user',client='old-client'))
        self.configure('youtube','dedicated',youtubeKey='new-youtube',client='malformed')
        self.configure('reddit','dedicated',contact='new_user',client='new-client',refresh='fixture-token')
        self.assertEqual(accounts.reader('youtube')[0],dict(youtubeKey='new-youtube'))
        self.assertEqual(accounts.reader('reddit')[1],'独立会话')
        self.assertNotIn('new-youtube',str(accounts.info()))
        self.assertNotIn('fixture-token',str(accounts.info()))
        self.configure('youtube','personal')
        self.assertEqual(accounts.reader('youtube')[0],dict(youtubeKey='old-youtube'))
        self.assertEqual(accounts.reader('reddit')[0]['client'],'new-client')
        with self.assertRaises(ValueError):
            accounts.configure(dict(site='youtube',mode='public',revision=0))
        state=accounts.info()['profiles']['youtube']
        accounts.command(dict(op='remove-profile',site='youtube',mode='dedicated',revision=state['revision']))
        self.assertEqual(accounts.reader('youtube')[0],dict(youtubeKey='old-youtube'))
        with self.assertRaises(ValueError):self.configure('youtube','dedicated')
        self.assertEqual(accounts.reader('youtube')[0],dict(youtubeKey='old-youtube'))

    def test_no_ambient_credentials_after_choice(self):
        with patch.dict(os.environ,YOUTUBE_API_KEY='old-key',REDDIT_CONTACT='fixture',REDDIT_REFRESH_TOKEN='ambient'), \
             patch.object(open_readers,'data',side_effect=AssertionError('API key used')) as data, \
             patch.object(open_readers,'ydl',return_value={'entries':[]}) as ydl, \
             patch.object(self.reader,'action',side_effect=AssertionError('legacy used')) as action, \
             patch('praw.Reddit') as api:
            for site in ('youtube','reddit'):
                self.assertEqual(accounts.info()['profiles'][site]['mode'],'legacy')
                self.configure(site,'public')
            self.fetch('youtube')
            self.assertTrue(self.fetch('reddit')['errors'])
            data.assert_not_called();ydl.assert_called_once();action.assert_not_called();api.assert_not_called()
            self.configure('reddit','dedicated',client='fixture',contact='test_user')
            api.return_value.subreddit.return_value.search.return_value=[]
            self.fetch('reddit')
            self.assertIsNone(api.call_args.kwargs['refresh_token'])
            self.assertEqual(self.reader.journal.view()['rows'][0]['mode'],'独立应用')

    def test_late_results_and_preselection(self):
        self.configure('youtube','dedicated',youtubeKey='fixture')
        hit=dict(source='youtube',title='test')
        def revoked(*args):
            self.configure('youtube','public')
            yield dict(hit,uid='old',kind='comment')
        partial=Mock()
        with patch.object(open_readers,'read',side_effect=revoked) as read:
            result=self.fetch('youtube',_selection=[hit],_lookup=[dict(accessRevision=1)],_partial=partial)
            self.assertFalse(result['rows']);partial.assert_not_called()
            self.assertIn('身份已变化',str(result['errors']))
            again=self.fetch('youtube',_selection=[hit],_lookup=[dict(accessRevision=1)])
            self.assertFalse(again['rows']);self.assertEqual(read.call_count,1)

    def test_pending_login_is_bound_to_profile(self):
        self.configure('telegram','dedicated',apiId='1234',apiHash='b'*32,channels='public_demo')
        with self.assertRaises(ValueError):accounts.reader('telegram')
        client=AsyncMock()
        client.session=SimpleNamespace(save=lambda:'session-fixture')
        client.qr_login.return_value=SimpleNamespace(url='tg://login?token=offline',wait=AsyncMock())
        with patch.object(accounts,'tg_client',return_value=client),patch.object(accounts.threading.Thread,'start'):
            start=dict(op='tg-start',mode='dedicated',revision=1)
            old=accounts.command(start);stale=accounts._login
            accounts.command(start)
            with self.assertRaises(ValueError):accounts.command(dict(op='tg-cancel',loginId=old['loginId']))
            asyncio.run(stale.auth())
            self.assertFalse(accounts.info()['profiles']['telegram']['ready']['dedicated'])
            asyncio.run(accounts._login.auth())
            self.assertEqual(accounts.reader('telegram')[1],'独立会话')
            self.configure('telegram','public')
            self.assertEqual(accounts.reader('telegram')[0],{'channels':['public_demo']})
            self.assertNotIn('session-fixture',str(accounts.info()))

    @unittest.skipUnless(sync_playwright and os.name=='nt','Needs local Edge')
    def test_switching_from_dialog(self):
        with patch.object(build,'snapshot',return_value=[]),sync_playwright() as pw:
            html=build.html().replace('normalize();render();threadOpening();runTracker();connectLive();',
                "normalize();render();ui['provider-settings']();")
            browser=pw.chromium.launch(channel='msedge',headless=True,args=['--disable-background-networking'])
            try:
                page=browser.new_page(viewport={'width':740,'height':690})
                errors=[]
                page.on('pageerror',lambda e:errors.append(str(e)))
                page.set_default_timeout(4200)
                base='http://127.0.0.1:18881/'
                def intercept(route):
                    req=route.request
                    if req.url==base:return route.fulfill(status=200,content_type='text/html; charset=utf-8',body=html)
                    if req.url==base+'source-account' and req.method=='POST':
                        return route.fulfill(status=200,json=accounts.command(req.post_data_json))
                    route.abort()
                page.route('**/*',intercept)
                page.goto(base)
                page.click('summary:has-text("平台能读到什么")')
                self.assertIn('按原帖查同一投稿人',page.inner_text('body'))
                page.click('summary:has-text("平台能读到什么")')
                import bili_profiles
                page.click('#bili-panel summary')
                page.select_option('#bili-mode','dedicated')
                def simulate_login(action,*args):
                    if action=='generate':return dict(url='https://passport.bilibili.com/demo')
                    return dict(status='success',credentials=dict(sessdata='isolated-secret',bili_jct='demo'))
                with patch.object(bili_profiles,'sdk',side_effect=simulate_login):
                    page.click('[data-a=bili-login]')
                    page.wait_for_selector('#bili-qr img')
                    page.wait_for_selector('#bili-feed:enabled')
                self.assertNotIn('isolated-secret',page.content())
                self.assertFalse(page.is_checked('#bili-feed'))
                page.check('#bili-feed')
                page.click('[data-a=bili-save]')
                page.wait_for_selector('#bili-panel summary:has-text("独立账号 · 账号首页")')
                self.assertEqual(bili_profiles.resolve(True)[0][2],'dedicated')
                page.select_option('#bili-mode','public')
                page.click('[data-a=bili-save]')
                page.wait_for_selector('#bili-panel summary:has-text("公开访客 · 公开巡游")')
                self.assertEqual(bili_profiles.resolve(True)[0][2],'public')
                page.click('#bili-panel summary')
                page.click('details[data-site=youtube] summary')
                f=page.locator('form[data-site=youtube]')
                f.locator('select').select_option('dedicated')
                self.assertTrue(f.locator('input').count(),(errors,f.inner_html()[:580]))
                f.locator('input').fill('offline-test-key')
                f.locator('button[type=submit]').click()
                page.wait_for_selector('details[data-site=youtube] summary:has-text("独立应用")')
                self.assertEqual(f.locator('input').input_value(),'')
                self.assertNotIn('offline-test-key',page.content())
                f.locator('select').select_option('public')
                f.locator('button[type=submit]').click()
                page.wait_for_selector('details[data-site=youtube] summary:has-text("仅公开")')
                self.assertEqual(accounts.reader('youtube')[0],{})
                self.assertFalse(errors,errors)
            finally:browser.close()

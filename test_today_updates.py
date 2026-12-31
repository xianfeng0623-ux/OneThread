"""Offline checks for explicit read receipts and distinct article/brief scroll marks."""
import os
import unittest
from unittest.mock import patch
import build
from test_conversations_ui import sync_playwright

@unittest.skipUnless(sync_playwright and os.name=='nt','Requires local Edge')
class TodayUpdates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(build,'snapshot',return_value=[]):
            cls.html=build.html().replace('normalize();render();threadOpening();runTracker();connectLive();',
                """normalize();
                if(!db.books?.length)db.books=Array.from({length:34},(_,i)=>({id:'book'+i,kind:'外部原文',title:'河流水文'+i,
                    author:'示例',at:now(),body:'雨季与下游河面水位。'.repeat(900)}));
                window.probe={show:()=>ui['desk-news'](),read:()=>db.newsRead||[],status:()=>newsCheck(),
                follow:()=>parsePortable(JSON.stringify(db)).follows,start:()=>qxRead('seen',0),count:()=>newsChanges().filter(x=>!x.seen).length,
                available:()=>{liveConnected=true;runs.set('demo',{reads:[{at:now()+1,site:'github',n:0}],routes:[]})},
                failed:()=>runs.get('demo').reads[0].error='本地模拟限流',
                pending:()=>runs.set('demo',{routes:[{status:'pending'}]}),
                add:(v)=>{evidence.length=0;videos.test={title:'山林',author:'示例',notes:[]};
                    evidence.push({id:'s',online:'demo',bv:'test',domain:'林业',group:'气候',engine:'研究模型',claim:'山林',kind:'评论',name:'山林',at:now()+1,
                    f:{statement:'山林',support:[{source:'github',quote:'山林',title:'山林'}],against:[],lifeKey:v,at:now()+1,relevance:'direct',state:'已复查'}})},
                tick:(version,clock)=>{Object.assign(evidence[0].f,{noticeKey:version,lifeKey:clock});newsRefresh()},
                copies:()=>{const a=evidence[0];const b=structuredClone(a);b.id='b';b.f.support[0].title='河流汇入林区';
                    const c=structuredClone(a);c.id='c';c.f.state='有异议';evidence.push(b,c);newsRefresh()},
                scope:s=>{liveCfg.sites=s;newsRefresh()},
                feed:h=>{liveConnected=true;threadData={newsHead:h,events:[]}},
                sync:()=>syncNewsHistory(true),fault:()=>newsError,
                open:()=>ui['qx-book']('book0'),close:closeDialog,
                receipt:()=>qxRead('reading-marks',[]), flush:keepReading};
                render();""").replace('if(typeof threadStart==="function")threadStart();','newsStartup();')
        pw=sync_playwright().start();cls.addClassCleanup(pw.stop)
        cls.browser=pw.chromium.launch(channel='msedge',headless=True,args=['--disable-background-networking'])
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.page=p=self.browser.new_page(viewport={'width':810,'height':665})
        self.errors=[]
        p.on('pageerror',lambda e:self.errors.append(e.stack or str(e)))
        p.route('**/*',lambda route:route.fulfill(status=200,content_type='text/html; charset=utf-8',body=self.html)
                if route.request.resource_type=='document' else route.abort())
        p.set_default_timeout(4000)
        p.goto('http://127.0.0.1:18881/')
        self.addCleanup(p.close)
        self.assertFalse(self.errors)

    def tearDown(self):
        self.assertFalse(self.errors,self.errors)

    def test_bulk_only_visible_and_reload(self):
        p=self.page
        self.assertEqual(p.evaluate('probe.count()'),34)
        p.evaluate('probe.show()')
        self.assertEqual(p.locator('[data-a=news-read]').count(),30)
        p.click('[data-a=news-page]')
        self.assertEqual(p.evaluate('probe.count()'),4)
        seen=p.evaluate('probe.start()')
        p.reload()
        self.assertEqual(p.evaluate('probe.count()'),4)
        p.goto('http://127.0.0.1:18881/?chat=independent')
        self.assertEqual(p.evaluate('probe.start()'),seen)
        self.assertEqual(p.evaluate('probe.count()'),4)

    def test_version_and_undo(self):
        p=self.page
        p.evaluate("probe.add('v1');probe.show()")
        p.click('[data-a=news-read] >> nth=0')
        self.assertEqual(p.evaluate('probe.count()'),34)
        p.click('[data-a=news-all]')
        p.click('[data-a=news-more]')
        p.click('[data-a=news-undo]')
        self.assertEqual(p.evaluate('probe.count()'),35)
        p.click('[data-a=news-read] >> nth=0')
        p.evaluate("probe.add('v2')")
        self.assertEqual(p.evaluate('probe.count()'),35)

    def test_distinct_empty_states(self):
        p=self.page
        self.assertIn('未连接',p.evaluate('probe.status()'))
        p.evaluate('probe.available()')
        self.assertIn('已检查',p.evaluate('probe.status()'))
        p.evaluate('probe.failed()')
        self.assertIn('模拟限流',p.evaluate('probe.status()'))
        p.evaluate('probe.pending()')
        self.assertIn('等待判断',p.evaluate('probe.status()'))

    def test_follow_by_text_only_new_updates(self):
        p=self.page
        p.evaluate("probe.add('v1');probe.show()")
        p.click('[data-a=news-follow]')
        p.fill('#watch-label','林木变化')
        p.fill('#watch-terms','林冠，山林')
        p.click('[data-a=news-follow-save]')
        self.assertEqual(len(p.evaluate('probe.follow()')),1)
        self.assertFalse(self.errors,self.errors)
        self.assertNotIn('关注「林木变化」',p.inner_text('#news-panel'))
        p.evaluate("probe.add('v2');probe.show()")
        self.assertIn('关注「林木变化」',p.inner_text('#news-panel'))
        p.click('[data-a=news-follow].jump')
        p.check('#watch-disabled')
        p.click('[data-a=news-follow-save]')
        self.assertNotIn('关注「林木变化」',p.inner_text('#news-panel'))
        p.on('dialog',lambda d:d.accept())
        p.click('[data-a=news-follow].jump')
        p.click('[data-a=news-follow-delete]')
        self.assertFalse(p.evaluate('probe.follow()'))

    def test_repeat_checks_do_not_reopen_the_same_notice(self):
        p=self.page
        p.evaluate("probe.add('legacy');probe.show()")
        p.click('[data-a=news-read] >> nth=0')
        p.evaluate("probe.tick('original','legacy')")
        self.assertEqual(p.evaluate('probe.count()'),34)
        p.click('[data-a=news-all]')
        p.click('[data-a=news-more]')
        p.click('[data-a=news-undo]')
        p.click('[data-a=news-read] >> nth=0')
        p.evaluate("probe.tick('original','checked')")
        self.assertEqual(p.evaluate('probe.count()'),34)
        p.evaluate("probe.tick('revised','final')")
        self.assertEqual(p.evaluate('probe.count()'),35)
        p.click('[data-a=news-read] >> nth=0')
        self.assertEqual(len(p.evaluate('probe.read()')),1)

    def test_group_for_same_case_only_and_revocation(self):
        p=self.page
        p.evaluate("probe.add('v1');probe.copies();probe.show()")
        self.assertEqual(p.evaluate('probe.count()'),36)
        p.click('details.news-group summary')
        self.assertIn('河流汇入林区',p.inner_text('.news-group'))
        p.click('.news-row:has(.news-group) [data-a=news-read]')
        self.assertEqual(len(p.evaluate('probe.read()')),2)
        self.assertEqual(p.evaluate('probe.count()'),35)
        p.click('[data-a=news-all]')
        p.click('[data-a=news-more]')
        p.click('.news-row:has(.news-group) [data-a=news-undo]')
        self.assertEqual(p.evaluate('probe.count()'),36)
        p.evaluate("probe.scope(['hackernews'])")
        self.assertNotIn('山林',p.inner_text('#news-panel'))
        self.assertEqual(p.evaluate('probe.count()'),34)
        p.evaluate("probe.scope(['github'])")
        self.assertEqual(p.evaluate('probe.count()'),36)

    def test_history_retries_from_last_page(self):
        import time
        p=self.page
        at=int(time.time())
        calls=[]
        def read(route):
            data=route.request.post_data_json
            cursor=data['cursor']
            calls.append(cursor)
            if len(calls)==2:
                route.abort()
                return
            stop=min(cursor+200,data['head'])
            events=[dict(id='item'+str(i),at=at,title='局部水文'+str(i),reason='研究') for i in range(cursor,stop)]
            route.fulfill(json=dict(events=events,cursor=stop,coverage=dict(limited=False)))
        p.route('**/research',read)
        p.evaluate('probe.feed(402);probe.show()')
        p.wait_for_selector('[data-a=news-retry]')
        self.assertIn('部分历史',p.inner_text('#news-panel'))
        self.assertEqual(p.evaluate('probe.count()'),234)
        p.click('[data-a=news-retry]')
        p.wait_for_function('()=>probe.count()===436')
        self.assertEqual(calls,[0,200,200,400])
        p.evaluate('probe.feed(403);probe.sync()')
        self.assertEqual(p.evaluate('probe.count()'),437)
        self.assertEqual(calls[-1],402)

    def test_restore_article_reading(self):
        p=self.page
        p.evaluate('probe.open()')
        p.evaluate('document.querySelector("#dialog").scrollTop=500')
        p.wait_for_function('()=>probe.receipt().length>0')
        p.evaluate('probe.close()')
        p.reload()
        p.evaluate('probe.open()')
        self.assertGreater(p.evaluate('document.querySelector("#dialog").scrollTop'),460)

"""Offline browser regressions for source scoping, citation retention and concurrent tabs."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import build

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


@unittest.skipUnless(sync_playwright and os.name == 'nt', 'Requires local Playwright and Edge')
class SourceScopeUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(os.environ.get('SHIWEN_TEST_DIR', build.ROOT.parents[1] / 'work'))
        root.mkdir(exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=root)
        cls.addClassCleanup(tmp.cleanup)
        cls.page_path = Path(tmp.name) / 'isolated.html'
        note = dict(engine='fixture', name='档案', claim='示例', body='原文示例', kind='字幕',
                    url='', time=1, question='依据', ask='', domain='资料', topic='档案')
        video = dict(bv='BV0000000000', title='示例', author='样本', lane='test', at=1, notes=[note],
                     duration=90, sub=1, asr=0, comments=0, parts=1, speech='', text=[])
        with patch.object(build, 'snapshot', return_value=[video]):
            page = build.html().replace('normalize();render();threadOpening();runTracker();connectLive();', """
              normalize();save();render();
              window.probe={harnessCatalog,localCommand,mapExtras,parseCommand,webMarkdown,db:()=>db,save,problem:()=>storageProblem,
                simulate:writer=>{
                    // Tab 2 read the same parent as us but its commit won the storage race.
                    const other=JSON.parse(storedText);
                    writer();
                    other.revision+=1;
                    other.writeTrail=other.writeTrail.slice(-15).concat('peer');
                    other.notes=[{id:'demo',text:'other window',parent:'a',at:12345}];
                    localStorage.setItem(key,JSON.stringify(other));
                    window.dispatchEvent(new StorageEvent('storage',{key}));
                }};
            """)
        if 'window.probe={' not in page:
            raise AssertionError('Source scope fixture failed to replace the normal startup')
        cls.page_path.write_text(page, encoding='utf8')
        pw = sync_playwright().start()
        cls.addClassCleanup(pw.stop)
        cls.browser = pw.chromium.launch(channel='msedge', headless=True,
                                         args=['--disable-background-networking'])
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.page = self.browser.new_page(offline=True)
        self.addCleanup(self.page.close)
        self.errors = []
        self.page.on('pageerror', lambda err: self.errors.append(str(err)))
        self.page.goto(self.page_path.as_uri())

    def tearDown(self):
        self.assertEqual(self.errors, [])

    def test_tool_catalog_and_trace(self):
        from workspace_reads import READS, PROPOSALS
        catalog, actions, trace = self.page.evaluate("""() => {
          const {harnessCatalog, localCommand, mapExtras} = window.probe;
          return [harnessCatalog, ['你现在有哪些工具？','你能调用哪些工具','列出全部工具','为什么待探索队列有重复线索？'].map(q=>localCommand(q)?.action),
            mapExtras({steps:[{name:'<x>',query:'<bad>',at:1710001111,count:2}]},false)]
        }""")
        self.assertEqual(catalog, dict(reads=READS,actions=PROPOSALS))
        self.assertEqual(actions,['help','help','help',None])
        self.assertIn('工具记录 · 1 次读取',trace)
        self.assertIn('&lt;bad&gt;',trace)
        self.assertNotIn('<x>',trace)

    def test_platform_in_subject_is_not_a_destination(self):
        cases = [
            ('在知乎搜 YouTube 字幕', 'YouTube 字幕', ['zhihu']),
            ('在油管和知乎搜 SQLite', 'SQLite', ['zhihu','youtube']),
            ('搜 GitHub 上的 YouTube 工具', 'GitHub 上的 YouTube 工具', []),
            ('在小飞机上搜 Stack Overflow 资料', 'Stack Overflow 资料', ['telegram']),
            ('在V2EX和Hacker News上查一下 Reddit 新闻', 'Reddit 新闻', ['v2ex','hackernews'])
        ]
        for text,query,sites in cases:
            with self.subTest(text=text):
                actual = self.page.evaluate("q=>probe.parseCommand(q,'general')",text)
                self.assertEqual(actual,dict(kind='search',query=query,sites=sites))

    def test_receipt_export_preserves_position(self):
        msg = dict(web=dict(query='demo',at=1701000305,records=[
            dict(id='web1',title='Transcript',source='youtube',kind='auto_caption',quote='Sample quote',
                 url='https://www.youtube.com/watch?v=abcde123456&t=183s'),
            dict(id='web2',title='Title',source='stack',kind='answer',quote='Sample reference',
                 url='javascript:alert(1)')]),webRefs=['web1'])
        text = self.page.evaluate("msg=>probe.webMarkdown(msg)",msg)
        self.assertIn('3:03',text)
        self.assertIn('183s',text)
        self.assertIn('已引用',text)
        self.assertNotIn('javascript:',text)

    def test_same_revision_preserves_distinct_edits_after_reload(self):
        self.page.evaluate("()=>probe.simulate(()=>{probe.db().bookmarks.push('book');probe.save()})")
        self.page.reload()
        self.assertEqual(self.page.evaluate('()=>probe.db().bookmarks'),['book'])
        self.assertEqual(self.page.evaluate('()=>probe.db().notes[0].text'),'other window')

    def test_same_note_conflict_gets_warning(self):
        self.page.evaluate("""()=>{
             probe.db().notes=[{id:'demo',text:'parent',parent:'a',at:1}];probe.save();
             probe.simulate(()=>{probe.db().notes[0].text='mine';probe.save()})
        }""")
        self.assertIn('其他窗口',self.page.evaluate('()=>probe.problem()'))
        self.assertEqual(self.page.evaluate('()=>probe.db().notes[0].text'),'mine')
        self.page.reload()
        self.assertEqual(self.page.evaluate('()=>probe.db().notes[0].text'),'other window')


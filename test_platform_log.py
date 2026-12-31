"""No external access. The journal records outcomes, never literal queries or errors."""
from pathlib import Path
from tempfile import TemporaryDirectory
import time
from unittest import TestCase
from unittest.mock import patch
import live_sources
from frontier import Frontier

class JournalTest(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.e=Frontier(self.root)
        self.addCleanup(self.e.close)
        self.reader=self.e.reader
        self.journal=self.reader.journal

    def test_coverage_prior_errors_and_privacy(self):
        before=int(time.time())
        self.journal.record('github','寻迹','公开',0,['429 private-token'])
        self.journal.record('qq','授权群检索','授权群',3)
        self.journal.record('telegram','单次检索','登录会话',0,['401'])
        for _ in range(165):self.journal.record('v2ex','巡游推荐','公开',1)
        report=self.journal.coverage(before)
        self.assertEqual((report['success'],report['failed']),(165,1))
        self.assertEqual(report['last']['status'],'限流或冷却')
        self.assertNotIn('token',str(report))
        self.assertEqual(self.journal.coverage(before+999)['failed'],0)
        self.assertFalse(report['limited'])
        with self.assertRaises(ValueError):self.journal.coverage(-1)

    def test_detail_and_cooldown(self):
        cfg=dict(sites=['v2ex'],_discover=True)
        def response(*args):
            return dict(rows=[],errors=['429 限流 @private-channel token=private'],log=[])
        with patch.object(live_sources.open_readers,'collect',side_effect=response) as mock:
            for _ in range(2):self.reader.fetch('v2ex','sensitive-term',cfg,lambda:True,lambda _:None)
            mock.assert_called_once()
        snap=self.journal.view()
        self.assertEqual(snap['today'][0],('v2ex',2,0))
        self.assertEqual(snap['rows'][0]['status'],'限流或冷却')
        self.assertGreater(snap['rows'][0]['until'],time.time())
        self.assertNotIn('private',str(snap))
        self.assertNotIn('sensitive',str(snap))

    def test_paging_and_aborted_reads(self):
        for i in range(62):self.journal.record('github','查找候选','公开',i)
        with patch.object(self.reader,'_fetch',side_effect=InterruptedError):
            with self.assertRaises(InterruptedError):self.reader.fetch('bilibili','private',{},lambda:False,None)
        a=self.journal.view()
        self.assertEqual(a['rows'][0]['status'],'已中断')
        self.assertTrue(a['more'])
        self.assertEqual(len(self.journal.view(60)['rows']),3)
        with self.assertRaises(ValueError):self.journal.view(-1)
        self.journal.record('private site','查找候选','公开')
        self.assertEqual(len(self.journal.view(60)['rows']),3)

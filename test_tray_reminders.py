"""Isolated schedule checks. No Windows notification is sent."""
from pathlib import Path
import tempfile
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor
from tray_reminders import Schedule


class Reminders(unittest.TestCase):
    def setUp(self):
        work=tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root=Path(work.name)
        self.schedule=Schedule(self.root)
        self.client=str(uuid.uuid4())
        self.item=dict(token=str(uuid.uuid4()),due=123)
        self.sent=[]

    def sync(self,rev,*items):
        return self.schedule.sync(dict(client=self.client,revision=rev,items=list(items)))

    def test_late_restart_and_concurrent_handoff(self):
        self.sync(1,self.item,dict(token=str(uuid.uuid4()),due=120))
        self.assertEqual(self.schedule.tick(self.sent.append,119),0)
        with ThreadPoolExecutor(2) as pool:
            list(pool.map(lambda _: Schedule(self.root).tick(self.sent.append,125),range(2)))
        self.assertEqual(self.sent,[2])
        self.assertEqual(self.sync(2,self.item)[self.item['token']]['sent'],125)
        self.assertEqual(self.schedule.tick(self.sent.append,129),0)

    def test_revoke_and_stale_client(self):
        self.sync(1,self.item)
        self.sync(3)
        self.sync(3)
        for v in (2,3):
            with self.assertRaises(ValueError):self.sync(v,self.item)
        self.assertEqual(self.schedule.tick(self.sent.append,123),0)

    def test_failed_delivery_retries_without_marking_sent(self):
        def unavailable(n):raise OSError('temporary')
        self.sync(1,self.item)
        self.schedule.tick(unavailable,123)
        self.assertEqual(self.sync(1,self.item)[self.item['token']],dict(sent=None,retry=183))
        self.assertEqual(self.schedule.tick(self.sent.append,182),0)
        self.assertEqual(self.schedule.tick(self.sent.append,183),1)

    def test_independent_spaces_and_profiles(self):
        self.sync(1,self.item)
        self.client=str(uuid.uuid4())
        self.sync(1)
        self.assertEqual(Schedule(self.root/'other').tick(self.sent.append,123),0)
        self.assertEqual(self.schedule.tick(self.sent.append,123),1)

    def test_bad_update_preserves_last_good_schedule(self):
        self.sync(1,self.item)
        for changes in [dict(due=True),dict(token='personal text'),dict(due=-1)]:
            with self.assertRaises(ValueError):self.sync(2,{**self.item,**changes})
        self.assertEqual(self.schedule.tick(self.sent.append,123),1)

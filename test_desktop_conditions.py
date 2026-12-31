import os
from unittest import TestCase, skipUnless
from unittest.mock import patch
from types import SimpleNamespace
import desktop_conditions as dc
from research_api import Research


class Conditions(TestCase):
    def setUp(self):
        self.r=r=Research.__new__(Research)
        r.synced=r.resident=True
        r.paused=r.closing=False
        r.channels=SimpleNamespace(cfg={})
        r.leases={}
        self.windows=dc.Windows()

    def test_last_window_and_out_of_order_request(self):
        r=self.r
        self.assertTrue(r.alive())
        dc.configure(r.channels.cfg,dict(keepWorking=False,idleMinutes=0))
        for sid in ['main','chat']:self.windows.touch(r.leases,sid,'poll',1)
        self.windows.touch(r.leases,'main','leave',3)
        self.assertTrue(r.alive())
        self.windows.touch(r.leases,'chat','leave',2)
        self.windows.touch(r.leases,'main','poll',2)
        self.assertFalse(r.alive())
        self.windows.touch(r.leases,'main','poll',4)
        self.assertTrue(r.alive())
        r.leases['main']=0
        self.assertFalse(r.alive())

    def test_idle_does_not_override_pause(self):
        r=self.r
        dc.configure(r.channels.cfg,dict(keepWorking=True,idleMinutes=5))
        with patch.object(dc,'idle_seconds',side_effect=[None,299,300,400]):
            self.assertFalse(r.alive())
            self.assertFalse(r.alive())
            self.assertTrue(r.alive())
            r.paused=True
            self.assertFalse(r.alive())

    def test_invalid_conditions(self):
        for value in (-1,True,1441,5.5,None):
            with self.assertRaises(ValueError):dc.configure({},dict(keepWorking=False,idleMinutes=value))

    @skipUnless(os.name=='nt','Windows shortcuts')
    def test_shortcut_in_private_temp_only(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from startup_link import shortcut
        with TemporaryDirectory() as temp:
            folder=Path(temp)
            self.assertFalse(shortcut('personal',folder=folder))
            self.assertTrue(shortcut('personal',True,folder=folder))
            self.assertTrue(shortcut('personal',folder=folder))
            self.assertFalse(shortcut('another',folder=folder))
            self.assertFalse(shortcut('personal',False,folder=folder))
            self.assertEqual(list(folder.iterdir()),[])

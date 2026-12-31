"""Offline tests for conversation tools. Never open a production research database or model."""
import concurrent.futures as futures
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import model_bridge
from research_api import Research


class ChatTools(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(dir=Path(__file__).parent/'runtime',ignore_cleanup_errors=True)
        self.addCleanup(temp.cleanup)
        for mock in [patch.object(model_bridge,'LEDGER',Path(temp.name)/'usage.sqlite'),
                     patch('frontier.Frontier.dispatch',lambda self:None)]:
            mock.start()
            self.addCleanup(mock.stop)
        self.app=Research(temp.name)
        self.addCleanup(self.app.close)
        self.e=self.app.engine
        self.cfg=dict(ai=True,sites=['bilibili'],limit=10)
        self.call('settings',cfg=self.cfg)

    def call(self,op,**body):
        return self.app.handle(dict(op=op,window='tester',**body))

    def test_state_distinguishes_ready_active_agent_and_completed_futures(self):
        j=self.e.launch('trial','材料调研',self.cfg,False)
        self.assertEqual(self.app.status()['active'],0)
        b=j['front'][0]
        t={'id':'assign','role':'director','goal':'核对材料','started':int(time.time())}
        j['team']={'tasks':[t]}
        f1=futures.Future()
        f2=futures.Future()
        try:
            self.e.live={(j['id'],b['id']):f1,(j['id'],t['id']):f2}
            state=self.app.status()
            self.assertEqual(state['activeByJob'],{'trial':2})
            self.assertEqual(state['work'][1]['title'],'核对材料')
            f1.set_result(None)
            self.assertEqual(self.app.status()['active'],1)
            self.assertEqual(len(self.app.status()['work']),1)
        finally:
            self.e.live.clear()

    def test_pauses_reject_stale_controls_and_can_resume_same_job(self):
        j=self.e.launch('trial','材料调研',self.cfg,False)
        self.call('pause',id='trial',fromChat=True,expected='running')
        for args in [dict(block=True,expected='paused'),dict(expected='running')]:
            with self.assertRaises(ValueError):self.call('chat-resume',id='trial',**args)
        self.call('global-pause',value=True,expected=False)
        with self.assertRaises(ValueError):self.call('chat-resume',id='trial',expected='paused')
        with self.assertRaises(ValueError):self.call('global-pause',value=False,expected=False)
        self.call('global-pause',value=False,expected=True)
        self.assertEqual(j['status'],'paused')
        self.call('chat-resume',id='trial',expected='paused')
        self.assertEqual(j['status'],'running')
        self.assertEqual(len(self.e.jobs),1)
        self.assertEqual(len(j['front']),1)
        with self.assertRaises(ValueError):self.call('chat-resume',id='trial',expected='paused')

    def test_branch_keeps_topic_paused_and_checks_revision(self):
        j=self.e.launch('trial','材料调查',self.cfg,False)
        self.call('pause',id='trial')
        b=j['front'][0]
        old=b['status']
        args=dict(id='trial',route=b['id'],expected=old,expectedRev=j['rev'],fromChat=True,action='hold')
        self.assertEqual(self.call('branch-control',**args)['jobs'][0]['routes'][0]['status'],'held')
        self.assertEqual(j['status'],'paused')
        args.update(action='release',expected='held')
        with self.assertRaisesRegex(ValueError,'状态已改变'):
            self.call('branch-control',**args)
        args['expectedRev']=j['rev']
        with self.assertRaisesRegex(ValueError,'权限已关闭'):
            self.call('branch-control',**args,block=True)
        self.assertEqual(b['status'],'held')
        self.call('branch-control',**args)
        self.assertEqual((b['status'],j['status']),(old,'paused'))
        self.assertEqual(model_bridge.budget(10)['used'],0)

    def test_unknown_sources_and_sensitive_input_do_not_leave_app(self):
        with patch.object(self.e.reader,'fetch') as fetch:
            for site,q,block in [('zhihu','太阳能',False),('qq','太阳能',False),
                                 ('bilibili','token=1',False),('bilibili','太阳能',True)]:
                with self.assertRaises(ValueError):self.call('chat-search',sites=[site],query=q,block=block)
            fetch.assert_not_called()

    def test_single_search_public_only_no_persistent_job_or_model_budget(self):
        def fetch(site,q,cfg,alive,note):
            self.assertFalse(cfg['asr'] or cfg['ocr'] or cfg['group'])
            row=dict(source=site,uid='1',body='太阳能是一种可再生能源',title='能源',thread='test',kind='comment',url='https://example.org/')
            return {'rows':[row,{**row,'source':'qq'},{**row,'url':'file:///private'}]}
        with patch.object(self.e.reader,'fetch',side_effect=fetch) as reader:
            data=self.call('chat-search',sites=['bilibili','bilibili'],query='太阳能')
            self.assertEqual(reader.call_count,1)
        self.assertEqual(data['sites'][0]['count'],1)
        self.assertEqual(len(data['records']),1)
        self.assertEqual(self.e.jobs,{})
        self.assertEqual(model_bridge.budget(10)['used'],0)
        self.assertEqual(self.app.status()['recentSearches'][0]['query'],'太阳能')

    def test_web_only_one_shot_does_not_grant_background(self):
        import web_search as w
        with patch.object(w,'ready',return_value=True),patch.object(w,'fetch',return_value=dict(rows=[],errors=[])) as search:
            self.call('chat-search',sites=['web'],query='太阳能',webMode='deep')
            cfg=search.call_args.args[1]
            self.assertEqual(cfg['_webMode'],'deep')
            self.assertTrue(cfg['_oneShot'])
            self.assertNotIn('web',self.e.prefs['sites'])
        link='https://github.com/a/b/issues/34'
        with self.assertRaises(ValueError):self.call('chat-search',sites=['bilibili'],query=link)

    def test_cancellation_is_visible_and_stops_in_flight_search(self):
        started=threading.Event()
        def fetch(site,q,cfg,alive,note):
            note('检索中')
            started.set()
            for _ in range(150):
                if not alive():break
                time.sleep(.02)
            return {'rows':[]}
        with patch.object(self.e.reader,'fetch',side_effect=fetch),futures.ThreadPoolExecutor(1) as pool:
            pending=pool.submit(self.call,'chat-search',sites=['bilibili'],query='太阳能')
            self.assertTrue(started.wait(2))
            self.assertEqual(self.call('sync')['runtime']['search']['progress']['bilibili'],'检索中')
            with self.assertRaises(ValueError):self.call('chat-search',sites=['bilibili'],query='太阳能')
            self.call('chat-stop-search')
            with self.assertRaisesRegex(ValueError,'已停止'):pending.result(2)
            self.assertEqual(self.app.status()['search'],{})
            self.assertFalse(self.app.status()['recentSearches'])


    def test_priority_requires_available_branch_and_enabled_engine(self):
        j=self.e.launch('trial','材料调查',self.cfg,False)
        b=j['front'][0]
        self.call('pause',id='trial')
        data=dict(id='trial',route=b['id'],expected='paused',fromChat=True)
        with self.assertRaises(ValueError):self.call('prioritize',**data,block=True)
        self.assertEqual(j['status'],'paused')
        self.call('prioritize',**data)
        self.assertTrue(b['manual'])
        self.assertEqual(j['status'],'paused')  # Raising priority does not authorize resuming a topic.
        with self.assertRaises(ValueError):self.call('prioritize',**data)

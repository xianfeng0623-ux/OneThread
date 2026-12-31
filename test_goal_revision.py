"""An explicit research change must retire the old workers and keep a usable rollback."""
import json
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from frontier import edge
import model_bridge
from research_api import Research
from test_lead_value import row


class Revision(unittest.TestCase):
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
        self.cfg=dict(ai=True,sites=['bilibili'],limit=20)
        self.call('settings',cfg=self.cfg,interests='能源发展')
        self.call('launch',topic='储能方案',cfg=self.cfg,track=True)

    def call(self,op,**body):
        return self.app.handle(dict(op=op,id='studyA',window='tester',**body))
    def current(self):
        return self.e.jobs['studyA']
    def change(self,topic,version=None,**kw):
        j=self.current()
        req=dict(expectedTopic=j['topic'],expectedGoal=j.get('goalId',''),expectedStatus=j['status'])
        req.update(kw)
        self.call('goal-restore' if version else 'goal-change',topic=topic,version=version,**req)
        return self.current()
    def test_pause_replan_restore_keep_tracking_and_previous_evidence(self):
        self.call('pause')
        old=self.current()
        old['outline']=dict(version='v1',groups=[dict(name='熔盐储热',scope='使用熔盐介质')])
        seed=old['front'][0]
        for idx,site in enumerate(('bilibili','qq')):
            label='低温储热' if not idx else '个人材料'
            self.e.add(old,label,label,seed['id'],'旧材料',edge(row(label,idx,site),label))
        j=self.change('工业余热怎么利用')
        self.assertEqual((j['topic'],j['status'],j['track']),('工业余热怎么利用','paused',True))
        self.assertFalse(j.get('outline'))
        self.assertEqual(j['priorMethods'][0]['name'],'熔盐储热')
        self.assertEqual(j['reused']['leads'],1)
        self.assertEqual(j['front'][1]['status'],'review')
        self.assertEqual(j['front'][0]['stage'],'seed')
        self.assertTrue(j['front'][0]['firstTurn'])
        restored=self.change('',j['goalHistory'][0]['version'])
        self.assertEqual(restored['outline'],old['outline'])
        self.assertEqual((restored['status'],restored['topic']),('paused',old['topic']))
        self.assertNotEqual(j['goalId'],restored['goalId'])
    def test_running_uses_new_plan_and_rejects_old_results(self):
        old=self.current()
        prev=old['front'][0];prev['status']='running'
        term='低温储热'
        self.e.add(old,term,term,prev['id'],'旧材料',edge(row(term,1),term))
        new=self.change('回收工业余热')
        seed=new['front'][0];seed['status']='running'
        self.assertFalse(self.e.still(old,prev))
        self.assertTrue(self.e.still(new,seed))
        self.e.save(old)
        with self.e.con() as db:
            self.assertEqual(json.loads(db.execute('select * from jobs').fetchone()[1])['topic'],new['topic'])
        with patch.object(self.e,'ask',return_value=dict(routes=[
                dict(label='换热器',query='工厂换热器回收',why='检查效率'),
                dict(label=term,query='低温储热装置选型',why='调查储能路线')])) as ask:
            self.e.seed(new,seed)
            self.assertEqual(ask.call_args.args[3],dict(topic='回收工业余热'))
        self.assertEqual([b['q'] for b in new['front']],['工厂换热器回收','低温储热装置选型'])
        self.assertTrue(all(b['firstTurn'] for b in new['front']))
    def test_two_backups_stale_editor_and_drop(self):
        for name in ['回收工业余热','分布式光伏','如何降低家庭耗电']:
            j=self.change(name)
        self.assertEqual([g['topic'] for g in j['goalHistory']],['分布式光伏','回收工业余热'])
        for kwargs in [dict(expectedGoal='stale'),dict(expectedTopic='old'),dict(expectedStatus='paused')]:
            with self.assertRaises(ValueError):self.change('风能利用',**kwargs)
        with self.assertRaises(ValueError):self.change('password=example')
        self.assertIs(j,self.current())
        def backups():
            with self.e.con() as db:return db.execute("select count(*) from settings where k like 'goal-history:%'").fetchone()[0]
        self.assertEqual(backups(),2)
        self.call('drop')
        self.assertEqual(backups(),0)

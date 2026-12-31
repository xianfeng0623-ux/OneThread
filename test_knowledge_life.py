"""Synthetic, offline records. No generation, platform calls or production writes."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import knowledge_life as life
import model_bridge as model
from frontier import Frontier
from research_api import Research
from test_collaboration import seed


class FactLife(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name)
        for guard in (patch.object(model,'LEDGER',self.base/'usage.sqlite'),
                      patch.object(model,'run',side_effect=AssertionError('No model calls'))):
            guard.start()
            self.addCleanup(guard.stop)
        self.e=Frontier(self.base)
        self.addCleanup(self.e.close)
        self.e.set_interest('森林研究')
        self.j=seed(self.e)
        self.j.update(status='paused',track=True)
        self.branch=self.j['front'][-1]
        self.baseFact=self.j['findings'].pop()
        self.baseFact.update(at=life.now()-100,domain='生态',group='测量',why='观测记录')
        self.e.record(self.j,self.branch,deepcopy(self.baseFact))
        self.f=self.j['findings'][0]

    def test_news_version_ignores_checks_but_not_criteria_or_evidence(self):
        initial=life.notice_key(self.f)
        before=life.state(self.f)
        self.f['life'].update(checked=life.now()+82,scheduled=life.now()+100)
        self.assertNotEqual(life.state(self.f),before)
        self.assertEqual(life.notice_key(self.f),initial)
        self.f['life']['condition']='仅适用于盆地'
        self.assertNotEqual(life.notice_key(self.f),initial)
        previous=life.notice_key(self.f)
        self.conflict()
        self.assertNotEqual(life.notice_key(self.f),previous)
        self.assertEqual(Research.snapshot(None,self.j)['findings'][0]['noticeKey'],life.notice_key(self.f))

    def conflict(self,quote='本次记录显示观测站已经拆除'):
        f=deepcopy(self.baseFact)
        f.update(state='存在分歧',against=[dict(f['support'][0],id='another',quote=quote)])
        self.e.record(self.j,self.branch,f)

    def change(self,choice,**fields):
        life.decide(self.j,self.f,dict(choice=choice,**fields))

    def test_new_counterevidence_preserved_after_keep(self):
        self.conflict()
        self.assertEqual(self.f['against'],[])
        self.assertIn('pending',self.f)
        self.change('keep')
        self.conflict()
        self.assertNotIn('pending',self.f)
        self.assertEqual(len(life.history(self.j,self.f)),2)
        self.assertIn('拆除',life.history(self.j,self.f)[0]['candidate']['against'][0]['quote'])
        self.conflict('本次记录显示观测站修建地点已有变化')
        self.assertIn('pending',self.f)
        self.assertEqual(self.j['status'],'paused')

    def test_replace_restore_restart_and_history_access(self):
        self.conflict()
        self.change('accept')
        self.assertEqual(self.f['state'],'存在分歧')
        self.change('0')
        self.assertEqual(self.f['state'],'待核实')
        self.assertEqual(self.f['versions'][0]['state'],'存在分歧')
        self.e.save(self.j)
        self.e.close()
        e=Frontier(self.base)
        self.addCleanup(e.close)
        j=e.jobs['forest']
        self.assertTrue(j['track'])
        self.assertEqual(j['status'],'paused')
        self.assertEqual(len(life.history(j,j['findings'][0])),3)
        j['cfg']['sites']=['zhihu']
        self.assertNotIn('观测站',str(life.history(j,j['findings'][0])))

    def test_same_source_new_wording_is_a_change(self):
        before=life.state(self.f)
        new=deepcopy(self.baseFact)
        new['support'][0]['quote']='原观测记录确认需要两人协作'
        self.e.record(self.j,self.branch,new)
        self.assertEqual(len(self.f['versions']),1)
        self.assertIn('两人',self.f['support'][0]['quote'])
        with self.assertRaises(ValueError):self.change('schedule',category='原理',expected=before)
        for i in range(5):
            item=deepcopy(new)
            item['support'][0]['quote']+=' 更新'+str(i)
            self.e.record(self.j,self.branch,item)
        self.assertEqual(len(self.f['versions']),2)
        self.assertEqual(len(life.history(self.j,self.f)),6)
        self.assertNotIn('factJournal',Research.snapshot(None,self.j))

    def test_review_never_invents_deadlines_or_reactivates_branches(self):
        self.assertEqual(life.timing({'timing':{'category':'限时活动','condition':'自行编造'}},[]),
                         {'category':'限时活动','condition':''})
        self.assertFalse(life.due(self.f))
        with self.assertRaises(ValueError):self.change('schedule',category='原理',starts=300,expires=200)
        self.change('schedule',category='价格与权益',reviewAt=life.now()-10)
        self.assertTrue(life.due(self.f))
        self.assertEqual(self.f['state'],'待核实')
        self.assertEqual(self.f['life']['expires'],0)
        self.assertEqual(self.j['status'],'paused')
        self.assertEqual(self.branch['status'],'complete')
        self.assertEqual(life.select(self.j,[self.branch])[1]['id'],self.f['id'])
        self.branch['userHold']='running'
        self.assertIsNone(life.select(self.j,[self.branch]))

    def test_reacquiring_same_document_across_rounds_preserves_receipts(self):
        from test_collaboration import source
        from verification import sample
        for n,t in [(7,100),(9,300)]:
            with patch('investigator.now',return_value=t):
                self.e.store(dict(id=self.j['id'],round=n),[dict(source(),published=80,author='张')])
        for n,t in [(7,100),(9,300)]:
            row,=self.e.rows(dict(id=self.j['id'],round=n))
            ref,=sample([row],'高度')
            self.assertEqual((ref['at'],ref['acquired'],ref['author']),(80,t,'张'))
        with self.e.con() as c:
            self.assertEqual(c.execute('select count(*) from docs').fetchone()[0],1)

    def test_a_new_audit_of_old_snippets_cannot_renew_the_deadline(self):
        f=self.f
        f['life'].update(reviewAt=100,scheduled=150,checked=81,category='价格与权益')
        ref=f['support'][0]
        f['full_support']=[ref['id']]
        candidate=deepcopy(f)
        candidate['at']=260
        life.absorb(self.j,f,candidate,self.branch['id'])
        self.assertEqual(f['life']['checked'],81)
        with patch.object(life,'now',return_value=300):
            for sample in [dict(ref,acquired=90),dict(ref,acquired=170,kind='snippet'),dict(ref,acquired=200,text='没有原引文')]:
                self.branch['reviewFinding']=f['id']
                life.finish_review(self.j,self.branch,candidate,[sample])
                self.assertTrue(life.due(f))
                self.assertEqual(f['life']['checked'],81)
            self.branch['reviewFinding']=f['id']
            life.finish_review(self.j,self.branch,candidate,[dict(ref,acquired=270)])
            self.assertFalse(life.due(f))
            self.assertEqual(f['life']['reviewAt'],300+30*86400)
            self.assertEqual(f['support'][0]['acquired'],270)
            self.assertEqual(self.j['status'],'paused')

    def test_expired_window_survives_recheck(self):
        self.change('schedule',category='产品与服务',reviewAt=100,expires=120)
        f=self.f
        ref=f['support'][0]
        f['full_support']=[ref['id']]
        f['life']['scheduled']=150
        self.branch['reviewFinding']=f['id']
        life.finish_review(self.j,self.branch,deepcopy(f),[dict(ref,acquired=160)])
        self.assertTrue(life.due(f))
        self.assertEqual(f['life']['expires'],120)
        self.assertIn('适用期',life.history(self.j,f)[0]['reason'])

    def test_tracking_uses_only_existing_window_and_paid_lane(self):
        self.change('schedule',category='产品与服务',reviewAt=life.now()-10)
        self.j.update(status='done',delay=life.now()+60)
        with patch.object(self.e,'parallel_limit',0),patch.object(self.e,'schedule_links'):
            self.e.dispatch()
            self.assertEqual(self.j['status'],'done')
            self.j['delay']=0
            self.e.dispatch()
            self.assertEqual(self.branch.get('reviewFinding'),self.f['id'])
            self.assertNotIn('firstTurn',self.branch)
            self.assertEqual(self.branch['status'],'ready')

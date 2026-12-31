"""Offline, isolated tests for scored queueing and bounded previews."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import lead_value as lv
import model_bridge as model
from frontier import Frontier,edge
from research_api import Research

def item(relation='adjacent',scores=(3,0,4,4,3,2,3),gap='meaning',cost=2,basis=()):
    return dict(id=1,relation=relation,scores=list(scores),gap=gap,cost=cost,reason='mechanism',basis=list(basis))

def result(x):
    return dict(value=dict(items=[x]))

def row(term,uid,site='bilibili',kind='comment'):
    return dict(uid=str(uid),thread='thread'+str(uid),kind=kind,source=site,
                body='第'+str(uid)+'条引文提到「'+term+'」能改变储能的效率，需要更多数据验证。',
                title=term+'的背景',url='https://example.invalid/'+str(uid))

class Scores(unittest.TestCase):
    def test_axes_and_cost(self):
        self.assertEqual(sum(lv.WEIGHTS),100)
        for i,w in enumerate(lv.WEIGHTS):
            s=[0]*7;s[i]=5
            self.assertEqual(lv.evaluate(item(scores=s),False)['points'],w)
        side=lv.evaluate(item(scores=(5,0,5,5,5,5,5),cost=5),True)
        self.assertEqual((side['total'],side['points'],side['priority']),(80,100,92))
        self.assertEqual(lv.evaluate(item(scores=(5,5,5,5,5,5,5)),True)['independent'],100)
    def test_bad_outputs_do_not_promote(self):
        for bad in ({'scores':[5]*6},{'scores':[5]*6+[True]},{'cost':0},{'cost':7},
                    {'relation':'invalid'},{'reason':'原始私密偏好'},{'gap':[]}):
            self.assertIsNone(lv.evaluate({**item(),**bad},False))
        self.assertEqual(lv.cited([1,2],[True,'1',2,2,10,0]),[2])
    def test_three_outcomes(self):
        for rel,gap,s,expected in [('unclear','meaning',1,'preview'),('none','noise',5,'archive'),
                ('direct','clear',4,'deepen'),('adjacent','meaning',3,'preview')]:
            r=lv.evaluate(item(rel,[s]*7,gap),False)
            self.assertEqual(lv.decide(r,True),expected)
        self.assertEqual(lv.decide(r,False,True,False),'watch')
        self.assertEqual(lv.decide(lv.evaluate(item(scores=[1]*7),True),False,True,True),'watch')

class Trial(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(dir=Path(__file__).parent/'runtime',ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        usage=patch.object(model,'LEDGER',self.folder/'usage.sqlite')
        usage.start();self.addCleanup(usage.stop)
        self.e=e=Frontier(self.folder);self.addCleanup(e.close)
        e.team.policy['enabled']=False  # legacy preview policy
        e.set_interest('仅在私有评估中使用的偏好')
        self.j=j=e.launch('studyA','储能方案',dict(ai=True,sites=['bilibili','zhihu','tieba']),False)
        e.rescreen(j)
        self.root=j['front'][0]
        self.root.update(stage='complete',status='complete')
        self.b=self.add('相变材料')
        fetch=patch.object(e.reader,'fetch',return_value={'errors':[]})
        self.fetch=fetch.start();self.addCleanup(fetch.stop)
        responder=patch.object(model,'run',return_value=result(item('unclear')))
        self.run_model=responder.start();self.addCleanup(responder.stop)
    def add(self,term):
        return self.e.add(self.j,term,term,self.root['id'],'初次出现',edge(row(term,0),term))
    def check(self):
        self.e.inspect(self.j,[self.b],self.e.signature,self.e.interest)
        self.assertEqual(self.b['stage'],'preview')
        self.assertNotIn(self.b,list(self.e.signals(self.j)))
    def advance(self,answer):
        self.run_model.return_value=answer
        self.b['status']='running'
        self.e.advance(self.j,self.b)
    def local(self):
        term=self.b['label']
        self.e.store(dict(id=self.j['id'],round=1),
            [row(term,0),row(term,1),row(term,2,kind='transcript'),row(term,3,site='qq')])
        self.e.store(dict(id='other',round=1),[row(term,4)])
    def test_local_recheck_and_direct_change(self):
        self.local();self.check()
        self.advance(result(item('direct',[4]*7,basis=[1,2])))
        b=self.b
        self.assertEqual((b['decision'],b['scope'],b['status'],b['rnd']),('deepen','map','ready',0))
        self.assertEqual((b['rating']['points'],b['preview']['local']),(80,2))
        self.assertEqual(len(b['preview']['refs']),2)
        self.assertEqual(b['initialRating']['relation'],'unclear')
        self.assertEqual(self.fetch.call_count,0)
        self.assertNotIn(self.e.interest,json.dumps(Research.snapshot(None,self.j),ensure_ascii=False))
        self.assertEqual(model.lane_for(self.j,b),'study')
        self.assertEqual(model.lane_for(self.j,self.root),'question')
        self.assertEqual(len(self.j['front']),2)
        self.assertFalse(self.j['findings'])
        self.assertFalse(self.j['reads'])
    def test_bounded_public_search_and_citation(self):
        self.check()
        self.fetch.side_effect=lambda site,q,cfg,*a:dict(candidates=[row(q,1,site,'snippet')])
        self.advance(result(item(basis=[1,2])))
        self.assertEqual(self.fetch.call_count,2)
        for a in self.fetch.call_args_list:
            self.assertEqual(a.args[1],self.b['label'])
            self.assertTrue(a.args[2]['_discover'])
            self.assertNotIn(self.e.interest,str(a.args[2]))
        self.assertEqual(self.b['scope'],'world')
        self.assertEqual(self.b['decision'],'deepen')
        self.assertFalse(any(x['local'] for x in self.b['preview']['refs']))
        self.assertEqual(self.b['stage'],'search')
    def test_empty_watch_new_source(self):
        self.check()
        self.advance(result(item()))
        self.assertEqual((self.b['decision'],self.b['status']),('watch','archive'))
        self.assertIsNone(self.e.choose(self.j))
        self.assertEqual(self.run_model.call_count,1)
        t=self.b['label']
        self.add(t)
        self.assertEqual(self.b['status'],'archive')
        self.e.add(self.j,t,t,self.root['id'],'再见',edge(row(t,8),t))
        self.assertEqual(self.b['status'],'review')
        self.assertEqual(len(self.j['front']),2)
    def test_private_or_uncited_entity_is_not_sent(self):
        for t in ['未在引文出现','a@b','https://url','用户名1234567']:
            self.assertFalse(lv.term_for({**self.b,'label':t}))
        self.b['ref']['source']='qq'
        self.assertFalse(self.e.can_preview(self.j,self.b))
        self.assertFalse(self.e.rating_input(self.j,[self.b],'')['candidates'][0]['excerpt'])
    def test_no_supported_reference_no_upgrade(self):
        self.check();self.local()
        self.advance(result(item('direct',[5]*7,basis=[200])))
        self.assertEqual(self.b['decision'],'watch')
        self.assertNotEqual(self.b['rating']['points'],100)
    def test_pause_while_searching(self):
        self.check()
        def pause(*a):
            self.j['status']='paused'
            return dict(candidates=[])
        self.fetch.side_effect=pause
        self.advance(result(item()))
        self.assertEqual(self.fetch.call_count,1)
        self.assertEqual(self.b['stage'],'preview')
        self.assertEqual(self.run_model.call_count,1)
        self.assertNotIn('preview',self.b)
    def test_reuse_retry_cache_and_budget(self):
        self.check()
        self.fetch.return_value=dict(candidates=[row(self.b['label'],1),row(self.b['label'],2)])
        self.advance({'error':'模型请求失败'})
        self.assertEqual(self.b['status'],'waiting')
        self.assertNotIn('previewCache',Research.snapshot(None,self.j)['routes'][-1])
        self.advance(result(item(basis=[1])))
        self.assertEqual(self.fetch.call_count,1)
        self.assertEqual(self.b['decision'],'deepen')
        self.assertNotIn('previewCache',self.b)
    def test_recover_once_with_legacy_queue(self):
        self.j.pop('leadVersion')
        self.b.update(status='ready',relation='adjacent',value=1)
        manual=self.add('节能装置')
        manual.update(status='ready',manual=True)
        self.e.upgrade_ratings(self.j)
        self.assertEqual(self.b['status'],'review')
        self.assertEqual(manual['status'],'ready')
        self.check()
        self.e.upgrade_ratings(self.j)
        self.assertEqual(self.b['stage'],'preview')
        self.assertIs(self.e.choose(self.j),manual)
        self.b.update(status='running')
        self.e.save(self.j)
        other=Frontier(self.folder);self.addCleanup(other.close)
        b=other.jobs[self.j['id']]['front'][1]
        self.assertEqual((b['stage'],b['status']),('preview','ready'))
    def test_preview_rotation_and_one_slot(self):
        self.check()
        x=self.add('储热技术');x.update(status='ready',value=5,relation='direct')
        self.assertIs(self.e.choose(self.j),self.b)
        self.j['lastPreview']=self.j['batch']
        self.assertIs(self.e.choose(self.j),x)
        self.j['batch']+=3
        self.assertIs(self.e.choose(self.j),self.b)
        x.update(status='running',stage='preview')
        self.assertIsNone(self.e.choose(self.j))
    def test_narrow_subtitle_context(self):
        def line(n,text,part=1,offset=0,site='bilibili'):
            return dict(row(self.b['label'],n,site=site,kind='transcript'),
                        thread='same',body=text,start=10+offset,part=part)
        self.e.store(dict(id=self.j['id'],round=1),[
            line(1,'此前有一句',offset=-2),line(2,'这里提到相变材料',offset=0),
            line(3,'另一个分段',part=2,offset=1),line(4,'同一条的结尾',offset=2),
            line(5,'很远的字幕',offset=30),line(6,'其他来源',offset=3,site='qq')])
        rows=lv.local_context(self.e,self.j['id'],self.b['label'],self.b['ref'],['bilibili'])
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['quote'],'这里提到相变材料')
        self.assertEqual(rows[0]['before'],'此前有一句')
        self.assertEqual(rows[0]['after'],'同一条的结尾')
    def test_quota_wait_does_not_lose_preview(self):
        self.check();self.local()
        model.configure(1,0);model.reserve('mine',1)
        self.advance(dict(error='今日共享额度已用完'))
        self.assertEqual((self.j['status'],self.b['status'],self.b['stage']),('quota','ready','preview'))
        self.assertTrue(self.b.get('previewCache'))
    def test_malformed_has_bounded_retry(self):
        self.run_model.return_value=result(dict(id=1,relation='direct',scores=[10]))
        for i in range(3):
            self.e.inspect(self.j,[self.b],self.e.signature,self.e.interest)
        self.assertEqual(self.b['status'],'archive')
        self.assertEqual(self.b['decision'],'watch')
    def test_public_sources_unavailable(self):
        self.check()
        self.fetch.return_value=dict(errors=['cooldown'])
        self.advance(result(item()))
        self.assertEqual(self.b['status'],'waiting')
        self.advance(result(item()))
        self.assertEqual(self.b['decision'],'watch')
        self.assertNotIn('rating',self.b.get('preview',{}))
        self.assertEqual(self.run_model.call_count,1)
    def test_changed_interest_discards_pending_review(self):
        self.local();self.check()
        def change(*a,**kwargs):
            self.e.set_interest('新的方向')
            return result(item('direct',[5]*7,basis=[1]))
        self.run_model.side_effect=change
        self.advance(result(item()))
        self.assertEqual(self.b['status'],'review')
        self.assertNotIn('rating',self.b)
        self.assertNotIn('previewCache',self.b)

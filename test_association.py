"""No real network, keys, platform sessions or model calls."""
import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from frontier import Frontier,edge
from verification import identity,now
import model_bridge as model
from association import public_query

class ReturnTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(dir=Path(__file__).parent/'runtime',ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.calls=[]
        self.prompt=patch.object(model,'run',side_effect=self.fixture)
        self.prompt.start();self.addCleanup(self.prompt.stop)
        usage=patch.object(model,'LEDGER',Path(tmp.name)/'ledger.sqlite')
        usage.start();self.addCleanup(usage.stop)
        self.e=e=Frontier(tmp.name)
        self.addCleanup(e.close)
        e.set_interest('减少水资源浪费')
        cfg=dict(ai=True,sites=['forum'])
        self.old=e.launch('existing','如何节约园林用水',cfg,False)
        self.source=e.launch('stream','材料科学',cfg,True,auto=True)
        for j in (self.old,self.source):
            e.rescreen(j)
            j['front'][0].update(stage='complete',status='complete',rnd=1)
            j['round']=1
        self.old['status']='done'
        self.doc=dict(source='forum',uid='original',kind='comment',thread='origin',title='织物',
                      body='液体沿多孔材料上行的现象叫毛细作用。',url='https://example.invalid/start')
        self.e.store(self.source,[self.doc])
        x=self.x=e.add(self.source,'毛细作用','毛细作用',self.source['front'][0]['id'],'评论',edge(self.doc,'毛细作用'))
        x.update(relation='adjacent',value=4,status='ready')
        e.scope(self.source)
        self.link=dict(id=1,target=1,reason='液体移动',hypothesis='多孔材料能在根部缓慢补水',counter='干燥的介质可能无效',
                       queries=['多孔介质 补水','纤维节水 局限'],value=4)
    def fixture(self,kind,data,limit):
        self.calls.append((kind,data))
        if kind=='interpret':return {'value':{'items':[dict(id=1,meaning='毛细现象',mechanism='材料传水',uses=['缓慢供水'])]}}
        if kind=='connect':return {'value':{'links':[self.link]}}
        if kind=='variants':return {'value':dict(variants=[dict(id=1,alternative='另一种材料',contrast='不同结构',query='吸水材料 对照')])}
        if kind=='revisit':return {'value':dict(claims=[],support=[dict(id='1',quote='伪造的引文在原文中找不到')],against=[],gap='缺对照组')}
        raise AssertionError('unexpected call '+kind)
    def activate(self):
        self.e.schedule_links()
        self.assertIsNotNone(self.e.associating)
        self.e.associating.result(5)
        return self.e.choose(self.old)
    def test_global_to_completed_and_no_cascade(self):
        b=self.activate()
        self.assertEqual(self.old['status'],'running')
        self.assertEqual(b['q'],'多孔介质 补水')
        self.assertNotIn(self.old['topic'],str(self.calls[0]))
        self.assertEqual(self.x['scope'],'world')
        self.assertEqual(self.e.link_batch(self.source,[self.old]),([],[]))
        self.assertEqual(b['ref']['key'],identity(self.doc))
        self.assertEqual(b['scope'],'map')
        self.assertNotIn(b,list(self.e.signals(self.old)))
        self.assertFalse(self.old['findings'])
        self.assertEqual(self.x['returns'][0]['route'],b['id'])
    def test_paused_target_not_reactivated(self):
        self.old['status']='paused'
        self.e.schedule_links()
        self.assertFalse(self.calls)
        self.assertEqual(self.old['status'],'paused')
    def test_source_revoked(self):
        self.old['cfg']['sites']=['bilibili']
        self.e.schedule_links()
        self.assertFalse(self.calls)
    def test_research_runs_queries_no_forged_conclusions(self):
        b=self.activate()
        hits=[]
        def fetch(site,q,*args):
            hits.append(q)
            r=dict(self.doc,uid='reply',thread='new',body='这是一条独立的材料，里面没有涉及节水实验。')
            return dict(rows=[self.doc,r],log=[],errors=[])
        self.e.reader.fetch=fetch
        b['status']='running'
        self.e.advance(self.old,b)
        self.assertEqual(hits,self.link['queries']+['吸水材料 对照'])
        self.assertEqual(b['bridge']['state'],'证据不足')
        self.assertEqual(b['bridge']['checkedRows'],1)
        self.assertEqual(b['bridge']['support'],[])
        self.assertFalse(self.old['findings'])
        self.assertEqual(b['status'],'complete')
    def test_no_unsafe_query_or_unknown_target(self):
        for q in ['https://example.invalid','@private','a'*40,'输入密码','AB;do']:
            self.assertEqual(public_query(q),'')
        self.link['target']=77
        self.assertIsNone(self.activate())
        self.assertEqual(self.old['status'],'done')
    def test_quota_stop_and_retry(self):
        with patch.object(model,'run',return_value={'error':'额度不足'}):
            self.assertIsNone(self.activate())
        self.assertEqual(self.source['status'],'quota')
        self.assertGreater(self.source['delay'],now())
        self.assertNotIn('considered',self.x)
        self.assertEqual(self.old['status'],'done')
    def test_no_match(self):
        with patch.object(model,'run',side_effect=[self.fixture('interpret',{},10),dict(value={'links':[]})]):
            self.assertIsNone(self.activate())
        self.assertEqual(self.old['status'],'done')
        self.assertEqual(self.x['considered'],[self.old['id']])
    def test_resume_partial_query_without_replaying(self):
        b=self.activate()
        # Query one was completed. Query two was opened before closing the window.
        b['bridge'].update(rounds=[2],attempt=1)
        b.update(status='running',rnd=3,q=b['bridge']['queries'][1])
        self.old.update(round=3)
        self.e.save(self.old)
        f=Frontier(self.e.root);self.addCleanup(f.close)
        f.set_interest(self.e.interest)
        job=f.jobs['existing'];route=f.choose(job)
        hits=[]
        def fake(site,q,*args):
            hits.append(q)
            return dict(rows=[],log=[],errors=[])
        f.reader.fetch=fake
        route['status']='running'
        f.advance(job,route)
        self.assertEqual(hits,b['bridge']['queries'][1:])
        self.assertEqual(route['bridge']['rounds'],[2,3,4])
        self.assertEqual(route['status'],'complete')
    def test_empty_review_keeps_proof(self):
        b=self.activate()
        h=b['bridge']
        h.update(rounds=[2,3],checked=1,state='有支持线索',support=[dict(id='confirmed')])
        self.old['round']=3
        self.e.again(b)
        self.e.reader.fetch=lambda *a:dict(rows=[],log=[],errors=[])
        b['status']='running'
        self.e.advance(self.old,b)
        self.assertEqual(h['state'],'有支持线索')
        self.assertEqual(h['support'][0]['id'],'confirmed')
        self.assertEqual(h['evidenceRounds'],[2,3])
        self.assertEqual(h['lastReview']['rounds'],[4,5,6])
    def test_late_worker_does_not_restore_deleted_task(self):
        del self.e.jobs[self.old['id']]
        with self.e.con() as c:c.execute("delete from jobs where id=?",(self.old['id'],))
        self.e.save(self.old)
        with self.e.con() as c:
            self.assertFalse(c.execute("select 1 from jobs where id=?",(self.old['id'],)).fetchone())
    def test_refuse_untraceable_link(self):
        self.x['ref']['quote']='不是材料里的话'
        self.assertIsNone(self.activate())
        self.assertEqual(self.old['status'],'done')

if __name__=='__main__':unittest.main()

"""Offline integration of the two scopes, decision agent, persistence and shared reads."""
import tempfile, unittest, threading,time
from pathlib import Path
from unittest.mock import patch
from frontier import Frontier,edge
import model_bridge as model, research_space as space
from test_lead_value import row,item,result
from decision_agent import wait
from investigator import choices

class TestDecisions(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(dir=Path(__file__).parent/'runtime')
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        wallet=patch.object(model,'LEDGER',self.root/'ledger.sqlite');wallet.start();self.addCleanup(wallet.stop)
        run=patch.object(model,'run',side_effect=self.respond);self.request=run.start();self.addCleanup(run.stop)
        self.e=Frontier(self.root);self.addCleanup(self.e.close);self.e.set_interest('公共交通')
        self.j=self.launch('metro')
        self.d=self.e.decisions
    def launch(self,id):
        j=self.e.launch(id,'如何缩短换乘时间'+id,dict(ai=True,sites=['bilibili']),False)
        self.e.rescreen(j);j['front'][0].update(status='complete',stage='complete')
        return j
    def add(self,j,term,scope='map'):
        b=self.e.add(j,term,term,j['front'][0]['id'],'原话',edge(row(term,len(j['front'])),term))
        wait(b);b.update(scope=scope,relation='direct' if scope=='map' else 'adjacent')
        return b
    def respond(self,role,data,limit,**kwargs):
        if role=='interest':return result(item('direct',scores=[1]*7))
        if role!='decision_agent':return {'error':'Unexpected'}
        if not data['observations']:return dict(value=dict(tools=[dict(action='read',ids=[0])]))
        return dict(value=dict(plan=[dict(id=len(data['leads'])-1,why='独立方案',opens='查明条件')],memory='补充新路径'))
    def schedule(self):
        with self.e.lock:self.d.schedule(model.budget(500))
        self.finish()
    def finish(self):
        stop=time.time()+4
        while self.d.live and time.time()<stop:time.sleep(.01)
        self.assertFalse(self.d.live)
    def test_low_score_and_tool_loop(self):
        a=self.add(self.j,'跨线换乘');a['status']='review'
        self.e.inspect(self.j,[a],self.e.signature,self.e.interest)
        self.assertEqual(a['status'],'pending')
        self.assertIsNone(self.e.choose(self.j))
        self.schedule()
        self.assertEqual(a['status'],'ready')
        self.assertIs(self.e.choose(self.j),a)
        self.assertEqual(self.d.books['metro']['history'][0]['calls'],2)
        self.assertNotIn('scores',self.request.call_args.args[1]['leads'][0])
        self.assertIn('跨线换乘',str(self.request.call_args.args[1]['observations']))
    def test_threshold_and_independent_global(self):
        self.e.prefs=choices(dict(ai=True,sites=['bilibili'],decisionThreshold=2))
        a=self.add(self.j,'桥梁');a['status']='running'
        b=self.add(self.j,'换乘通道')
        self.schedule();self.request.assert_not_called()
        c=self.add(self.j,'公交接驳')
        other=self.launch('shuttle')
        self.add(other,'车站设计','world');self.add(self.j,'车站建筑','world')
        self.schedule()
        self.assertEqual(self.d.books['world']['history'][-1]['count'],2)
        self.assertEqual(self.d.books['metro']['history'][-1]['count'],2)
        self.assertEqual((a['status'],b['status'],c['status']),('running','pending','ready'))
        self.schedule();self.assertEqual(len(self.d.books['metro']['history']),1)
        self.assertEqual(self.e.choose(self.j,'study')['label'],'公交接驳')
    def test_unmodified_pending_not_billed_again(self):
        self.request.side_effect=None;self.request.return_value=dict(value=dict(plan=[],memory='等待更多资料'))
        a=self.add(self.j,'间歇换乘')
        self.schedule();self.schedule()
        self.assertEqual(self.request.call_count,1)
        self.assertEqual(a['status'],'pending')
        self.d.control(dict(scope='metro',action='force'));self.schedule()
        self.assertEqual(self.request.call_count,2)
    def test_pause_and_stale_commit(self):
        a=self.add(self.j,'公园站')
        def respond(*args):
            with self.e.lock:self.d.control(dict(scope='metro',id='metro',route=a['id'],action='defer'))
            return dict(value=dict(plan=[dict(id=0,why='错误覆盖')]))
        self.request.side_effect=respond
        self.schedule()
        self.assertEqual(a['status'],'archive')
        self.d.control(dict(scope='metro',id='metro',route=a['id'],action='restore'))
        self.j['status']='paused';self.schedule()
        self.assertEqual(self.request.call_count,1)
    def test_budget_and_manual(self):
        a=self.add(self.j,'换乘设施')
        self.d.schedule(dict(remaining=0,shared=0));self.request.assert_not_called()
        self.d.control(dict(scope='metro',id='metro',route=a['id'],action='pin'))
        self.assertIs(self.e.choose(self.j),a)
    def test_shared_search_no_private(self):
        secret=self.add(self.j,'私有材料');secret['ref']['source']='qq'
        b=self.add(self.j,'公开项目')
        self.j['status']='paused'
        data=space.records(self.e)
        self.assertNotIn('私有材料',str(data))
        self.assertIn(b['label'],str(data))
        self.assertTrue(space.search(self.e,b['label'],data,vector=False)['items'])
    def test_workspace_lookup(self):
        self.add(self.j,'自动接驳')
        self.request.side_effect=[dict(value=dict(_lookup=dict(kind='待定',query='自动接驳'))),dict(value=dict(report='读到'))]
        with patch.object(space.semantic_index,'ready',return_value=False):
            r=space.invoke(self.e,self.j,'audit',{'_crew':{'study':{}}},30)
        self.assertEqual(r['value']['report'],'读到')
        self.assertIn('自动接驳',self.request.call_args.args[1]['_crew']['lookups'][0]['items'][0]['name'])
    def test_agent_transfer_and_persisted_memory(self):
        a=self.add(self.j,'换乘统计')
        self.request.side_effect=None
        self.request.return_value=dict(value=dict(plan=[],world=[0],memory='转入全局'))
        self.schedule()
        self.assertEqual(a['scope'],'world')
        self.e.scope(self.j);self.assertEqual(a['scope'],'world')
        from decision_agent import Decisions
        manager=Decisions(self.e)
        self.assertEqual(manager.books['metro']['history'][0]['memory'],'转入全局')
        manager.close()
    def test_ranking_and_privacy(self):
        rows=[dict(id='a',name='站台 4.5',quote='发车',links=['k']),dict(id='b',name='换乘',quote='4.5',links=['k']),dict(id='c',name='站台 4.7',quote='发车')]
        out=space.search(self.e,'站台 4.5',rows,vector=False)
        self.assertEqual([x['id'] for x in out['items']],['a','b'])
        self.request.assert_not_called()


    def test_actual_fifty_threshold(self):
        j=self.j
        j['front'][0]['status']='running'
        for i in range(49):self.add(j,'城市枢纽'+str(i))
        self.schedule()
        self.request.assert_not_called()
        self.add(j,'机场联运')
        self.schedule()
        self.assertEqual(self.d.books['metro']['history'][0]['count'],50)
        self.assertEqual(sum(b['status']=='ready' for b in j['front']),1)
    def test_duplicate_preserves_its_evidence_and_triggers_delegation(self):
        a=self.add(self.j,'市域线');b=self.add(self.j,'市域线路')
        self.request.side_effect=None
        self.request.return_value=dict(value=dict(plan=[dict(id=0,why='新机制')],
            duplicates=[dict(id=1,sameAs=0,why='同一线路别称')],delegate=[dict(id=0,role='scout',goal='核实市域线来源')]))
        self.schedule()
        self.assertEqual(b['sameAs'],a['id'])
        self.assertTrue(b['ref'])
        self.assertEqual(self.j['team']['tasks'][0]['role'],'scout')
    def test_new_mechanisms_before_repeat(self):
        items=['换乘站新站口','分段计费','换乘站旧站口','夜间接驳','自行车接驳','周末车次']
        routes=[self.add(self.j,k) for k in items]
        mechanisms=['站口','票制','站口','夜班线路','慢行网络','周末时刻表']
        self.request.side_effect=None
        self.request.return_value=dict(value=dict(plan=[
            dict(id=i,why='待查',mechanism=m,lane='extend' if i in (0,5) else 'open',opens='核查这一条件')
            for i,m in enumerate(mechanisms)]))
        self.schedule()
        row=self.d.books['metro']['history'][-1]
        self.assertEqual([p['term'] for p in row['selected']], [items[i] for i in (1,3,4,0,5,2)])
        self.assertEqual((row['mix']['actual'],row['mix']['extended']),(3,2))
        self.assertIs(self.e.choose(self.j),routes[1])
        from decision_agent import mix_target
        self.assertEqual(mix_target(choices({'newShare':25,'decisionWindow':8}))['open'],2)

    def test_regular_study_has_only_requested_stop_rules(self):
        cfg=dict(ai=True,sites=['bilibili'])
        for bad in (True,0,-1,100001,'15'):
            with self.assertRaises(ValueError):
                self.e.launch('bad','测试课题',cfg,False,study_calls=bad)
            self.assertNotIn('bad',self.e.jobs)
        j=self.e.launch('normal','扬声器',cfg,False,study_calls=15)
        self.assertEqual([j['studyPolicy'][k] for k in ('calls','quiet','until')],[15,0,0])
        with self.assertRaises(ValueError):
            self.e.launch('normal','扬声器',cfg,False,study_calls=18)

    def test_single_guide_job_has_its_own_stop_condition(self):
        j=self.e.launch('tour','桥梁设计',dict(ai=True,sites=['bilibili']),False,guide_calls=6)
        self.assertFalse(j['track'])
        self.assertEqual(j['studyPolicy']['calls'],6)
        self.assertGreater(j['studyPolicy']['until'],time.time()+550)
        self.assertNotIn('studyPolicy',self.j)
        with self.assertRaises(ValueError):
            self.e.launch('tour','再次提问',dict(ai=True,sites=['bilibili']),False,guide_calls=1)

    def test_manual_order_survives(self):
        a=self.add(self.j,'快线');b=self.add(self.j,'慢线')
        for x in (a,b):x.update(status='ready',manual=True)
        self.d.control(dict(scope='metro',id='metro',route=b['id'],action='up'))
        self.assertIs(self.e.choose(self.j),b)
    def test_global_respects_protected_budget(self):
        self.add(self.j,'车站设计','world')
        with self.e.lock:self.d.schedule(dict(remaining=3,shared=0))
        self.finish();self.request.assert_not_called()
    def test_explicit_research_question(self):
        self.request.side_effect=None;self.request.return_value={'value':{'answer':'没有在查'}}
        self.assertEqual(self.d.consult(dict(scope='metro',text='在查什么'))['answer'],'没有在查')
        self.assertEqual(self.d.view()['queues']['metro']['messages'][0]['question'],'在查什么')
    def test_workspace_duplicate_artifact(self):
        e=self.e;j=self.j
        self.assertTrue(e.team.enqueue(j,'study_lead','mine','核实同城线路官方定价原文'))
        self.assertFalse(e.team.enqueue(j,'world_lead','scout','查找同城线路官方定价原文'))
        self.assertEqual(len(j['team']['tasks']),1)
        self.assertIn('world_lead',j['team']['tasks'][0]['also'])


    def test_agent_rewrites_term_and_discards_noise(self):
        a=self.add(self.j,'行的方式')
        a['ref']['quote']='这里所说的出行的方式，是公交站和学校之间的预约摆渡。'
        a['rating']=dict(features=dict(role='fragment'))
        b=self.add(self.j,'这个真的')
        self.request.side_effect=None
        self.request.return_value=dict(value=dict(plan=[dict(id=0,name='校园预约接驳',query='学校 公交预约摆渡',
            basis='公交站和学校之间的预约摆渡',why='独立的接驳方式')],discard=[dict(id=1,why='仅为口头语')]))
        self.schedule()
        self.assertEqual((a['rawLabel'],a['label'],a['q']),('行的方式','校园预约接驳','学校 公交预约摆渡'))
        self.assertEqual(a['ref']['quote'],'这里所说的出行的方式，是公交站和学校之间的预约摆渡。')
        self.assertIs(self.e.choose(self.j),a)
        self.assertEqual((b['status'],b['decision']),('archive','discard'))
        self.assertEqual(len(self.d.books['metro']['history'][0]['discarded']),1)
    def test_rewrite_is_not_constrained_to_verbatim_text(self):
        from decision_agent import wording
        a=self.add(self.j,'的方式')
        a['rating']=dict(features=dict(role='fragment'))
        self.assertIsNone(wording(a,{}))
        self.assertEqual(wording(a,dict(name='校园接驳',query='university shuttle public transport')),('校园接驳','university shuttle public transport'))
        self.assertEqual(wording(a,dict(query='通学巴士')),('通学巴士','通学巴士'))
        self.assertIsNone(wording(a,dict(query='密码: secret')))
    def test_discard_only_batch(self):
        a=self.add(self.j,'离题语句')
        self.request.side_effect=None
        self.request.return_value=dict(value=dict(plan=[],discard=[dict(id=0,why='与调查无关')]))
        self.schedule()
        self.assertEqual(a['decision'],'discard')
        self.assertIsNone(self.e.choose(self.j))


    def test_fulltext_paging_and_membership(self):
        import decision_agent as agent
        doc=dict(row('短语',1),body='介绍上下文'+'文'*3150+'下一节提到短语和相关条件')
        a=self.add(self.j,'短语')
        a['ref']=edge(doc,'短语')
        self.e.store(dict(id=self.j['id'],round=1),[doc])
        first=agent.read_source(self.e,self.j,a['ref'])
        self.assertIn('介绍上下文',first['text'])
        self.assertEqual(first['nextOffset'],3000)
        self.assertIn('下一节',agent.read_source(self.e,self.j,a['ref'],first['nextOffset'])['text'])
        other=self.launch('other')
        self.assertNotIn('介绍上下文',agent.read_source(self.e,other,a['ref'])['text'])
        self.assertIn('error',agent.read_source(self.e,self.j,dict(a['ref'],source='qq')))


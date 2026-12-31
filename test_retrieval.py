"""Offline regressions for planning, platform fanout, model selection and vector fallback."""
import tempfile, unittest, threading
from unittest.mock import patch
from pathlib import Path
import frontier, model_bridge as mb, live_sources as src, semantic_index, retrieval
from verification import sample

def article(name,index,site='zhihu'):
    return dict(thread='article:'+str(index),uid=str(index),url='https://example.org/p/'+str(index),
                title=name,body=name+' 的详细原文数据供查证',kind='article',source=site)

class Retrieval(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(dir=Path(__file__).parent/'runtime',ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        for p in (patch.object(mb,'LEDGER',self.root/'usage.db'),patch.object(mb,'run',return_value={'error':'offline'})):
            p.start();self.addCleanup(p.stop)
        self.e=frontier.Frontier(self.root)
        self.addCleanup(self.e.close)
        self.e.set_interest('了解科技')
        self.cfg=dict(ai=True,sites=['zhihu'],depth=3)

    def job(self,auto=False):
        j=self.e.launch('new','森林变化',self.cfg,False,auto=auto)
        b=j['front'][0]
        b['status']='running'
        return j,b

    def test_short_question_parallel_plan_dedup_limits_and_resume(self):
        j,b=self.job()
        self.assertEqual(b['stage'],'seed')
        plan=['森林 遥感','遥感 森林','森林 遥感教程','气候变化 林地','token=private','树木年轮','城市建成区侵占','多余的方向']
        with patch.object(self.e,'ask',return_value={'routes':[dict(query=x,label=x,why='比较') for x in plan]}):
            self.e.seed(j,b)
        self.assertEqual([x['q'] for x in j['front']],['森林 遥感','气候变化 林地','树木年轮','城市建成区侵占'])
        self.assertTrue(all(mb.lane_for(j,r)=='question' for r in j['front']))
        child=self.e.add(j,'新发现','新发现',b['id'],'后续')
        self.assertEqual(mb.lane_for(j,child),'study')
        j['status']='paused'
        self.e.save(j)
        with patch.object(self.e,'ask') as planner:
            self.e.launch('new',j['topic'],self.cfg,False)
            planner.assert_not_called()
        self.assertEqual(len(j['front']),5)
        self.e.again(b)
        self.assertEqual(mb.lane_for(j,b),'study')

    def test_three_initial_routes_share_actual_worker_pool(self):
        j,b=self.job()
        b['status']='ready'
        barrier=threading.Barrier(3,timeout=4)
        seen=set();planned=threading.Event()
        def collect(job,direction):
            seen.add(direction['q']);planned.set()
            barrier.wait()
            direction['status']='complete'
        plan=dict(routes=[dict(label=x,query=x) for x in ['林地 遥感','树木年轮','降水量变化']])
        with patch.object(self.e,'ask',return_value=plan),patch.object(self.e,'collect',side_effect=collect):
            self.e.dispatch()
            self.assertTrue(planned.wait(3))
            self.e.dispatch()
            for f in list(self.e.live.values()):f.result(6)
        self.assertEqual(len(seen),3)

    def test_autonomous_and_invalid_model_responses(self):
        j,b=self.job(True)
        with patch.object(self.e,'ask',return_value={'routes':[{'query':'雨林调查'},{'query':'环境 公报'}]}):
            self.e.seed(j,b)
        self.assertTrue(all(mb.lane_for(j,r)=='background' for r in j['front']))
        self.assertNotIn('firstTurn',b)
        j2=self.e.launch('other','湖泊面积',self.cfg,False)
        x=j2['front'][0];x['status']='running'
        with patch.object(self.e,'ask',side_effect=RuntimeError('offline')):self.e.seed(j2,x)
        self.assertEqual((x['q'],x['stage']),('湖泊面积','search'))

    def test_cancellation_prevents_plan_commit(self):
        j,b=self.job()
        def cancel(*a):
            j['status']='paused'
            return dict(routes=[dict(query='林地 遥感')])
        with patch.object(self.e,'ask',side_effect=cancel):
            with self.assertRaises(InterruptedError):self.e.seed(j,b)
        self.assertEqual(len(j['front']),1)
        self.assertEqual(b['stage'],'seed')

    def test_model_only_selects_known_ids(self):
        self.assertEqual(retrieval.pick(['a','b'],[False,2,2,9,-1],3),(['b'],True))
        self.assertEqual(retrieval.pick(['a','b'],[],3),([],True))
        self.assertEqual(retrieval.pick(['a','b'],['bad'],1),(['a'],False))
        self.assertRaises(ValueError,frontier.choices,dict(depth=7))
        self.assertEqual(frontier.choices({})['depth'],3)

    def test_selection_batch_is_shared_across_platforms(self):
        self.cfg.update(sites=['zhihu','tieba'])
        j,b=self.job();b['stage']='search'
        def action(op,args,folder):
            site='zhihu' if 'zhihu' in op else 'tieba'
            if 'search' in op:
                entries=[article('森林变化 数据'+str(i),i,site) for i in range(5)]
                if site=='tieba':
                    for n,r in enumerate(entries):r['thread']=str(1000+n)
                return {},entries,''
            key=args['ref']
            return {},[article('森林变化研究',key,site)],''
        def judge(job,direction,kind,data):
            self.assertEqual(kind,'select_hits')
            self.assertEqual(set(data['platforms']),{'zhihu','tieba'})
            return {'picks':{'zhihu':[1,2,3,4],'tieba':[]}}
        with patch.object(self.e.reader,'action',side_effect=action),patch.object(self.e,'ask',side_effect=judge) as ask:
            self.e.collect(j,b)
        self.assertEqual(ask.call_count,1)
        self.assertEqual(len(self.e.read_round(j['id'],1)),3)
        self.assertEqual(sorted(b['done']),['tieba','zhihu'])
        self.assertEqual(sorted(v['chosen'] for v in j['reads'] if 'sample' in v),[0,3])

    def test_missing_embeddings_still_reads_distinct_lexical_results(self):
        pool=[article('森林变化的历史分析',1),article('森林变化的历史分析',2),article('森林变化 现代测量',3),article('经济学',4)]
        with patch.object(semantic_index,'search',side_effect=RuntimeError('unavailable')):
            hits,method=retrieval.shortlist(self.root,'森林变化',pool,[],src.score,3)
        self.assertEqual(len(hits),2)
        self.assertEqual(method,'关键词')

    def test_passages_cover_multiple_threads(self):
        rows=[article('森林变化'+str(i),i//6) for i in range(18)]
        for i,r in enumerate(rows):r['uid']=str(i)
        data=sample(rows,'森林变化',3,root=self.root)
        self.assertEqual(len({v['thread'] for v in data}),3)

    def test_semantic_result_survives_the_second_filter(self):
        q='如何复刻一个人的声音'
        titles=['让机器学会模仿你的嗓音','零样本语音合成只需三秒参考音频','语音克隆入门教程','一个人如何高效学习','海上风电机组吊装流程']
        rows=[dict(article(name,i),body='') for i,name in enumerate(titles)]
        if not semantic_index.ready():self.skipTest('no local model')
        found,method=retrieval.shortlist(self.root,q,rows,[],src.score,3)
        self.assertIn('BGE',method)
        self.assertEqual({x['title'] for x in found[:3]},set(titles[:3]))
        self.assertTrue(all(src.score(q,v)==0 for v in found[:3]))
        selected=article(found[0]['title'],1)
        self.assertEqual(frontier.relevant([selected],q),[])
        self.assertEqual(frontier.relevant([selected],q,{'zhihu':[selected['thread']]}),[selected])


    def test_semantic_corroboration_adds_evidence_without_grading_it(self):
        j,b=self.job()
        j['round']=1
        rows=[article('等效材料替代方案',1),article('无关的游戏消息',2)]
        self.e.store(j,rows)
        index={}
        claim=dict(name='提高耐热性',statement='选择能承受高温的合成物')
        with patch.object(retrieval,'vector_scores',side_effect=lambda root,q,pool:{i:.69 if r['uid']=='1' else .22 for i,r in enumerate(pool)}):
            self.e.corroborate(j,[claim],index)
        self.assertEqual([p['title'] for p in index.values()],['等效材料替代方案'])
        self.assertEqual(j['findings'],[])

    def test_no_previews_leak_to_the_evidence_pool_or_platform_query(self):
        j,b=self.job()
        b.update(stage='search',q='光谱',plan={'label':'恒星 光谱','why':'确认谱线来源'})
        def action(op,args,folder):
            if 'search' in op:
                self.assertEqual(args['query'],'光谱')
                return {},[dict(article('光谱 观测数据'+str(i),i),kind='snippet') for i in range(5)],''
            return {},[article('新读到的不同正文',args['ref'])],''
        with patch.object(self.e.reader,'action',side_effect=action),patch.object(self.e,'ask',side_effect=RuntimeError('offline')):
            self.e.collect(j,b)
        rows=self.e.read_round(j['id'],1)
        self.assertEqual(len(rows),3)
        self.assertTrue(all(x['kind']=='article' for x in rows))
        self.assertFalse(j['reads'][0]['reviewed'])
        self.assertEqual(j['reads'][0]['opened'],3)
        self.assertEqual(len(frontier.relevant(rows,b['q'],b['selectedThreads'])),3)

    def test_search_review_respects_midflight_source_revocation(self):
        j,b=self.job()
        b['stage']='search'
        def decide(*args):
            j['cfg']['sites']=['tieba']
            return {'picks':{'zhihu':[1]}}
        with patch.object(self.e.reader,'action',return_value=({},[article('森林变化',1)],'')) as read,patch.object(self.e,'ask',side_effect=decide):
            self.e.collect(j,b)
        self.assertEqual(read.call_count,1)
        self.assertFalse(self.e.read_round(j['id'],1))

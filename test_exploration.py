"""Run locally with python -B -m unittest test_exploration. No upstream requests."""
import os,time,tempfile,threading,unittest
from pathlib import Path
from unittest.mock import patch
import frontier,verification,live_sources,model_bridge
from frontier import Frontier,edge,now
from research_api import Research

def row(term,site='bilibili',text=None):
    return dict(uid=term,source=site,thread=term,title=term,kind='comment',
                url='https://example.invalid/'+term,body=text or '评论提到'+term+'的具体使用方式')

class Discovery(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(dir=Path(__file__).parent/'runtime',ignore_cleanup_errors=True)
        self.addCleanup(self.temp.cleanup)
        self.ledger=patch.object(model_bridge,'LEDGER',Path(self.temp.name)/'usage.sqlite')
        self.ledger.start();self.addCleanup(self.ledger.stop)
        self.offline=patch.object(model_bridge,'run',return_value={'error':'offline test'})
        self.offline.start();self.addCleanup(self.offline.stop)
        self.e=Frontier(self.temp.name)
        self.addCleanup(self.e.close)
        self.e.set_interest('降低成本和思维工具')
        self.j=self.e.launch('topic_1','免费 Token',dict(ai=True,sites=['bilibili','zhihu']),False)
        self.e.rescreen(self.j)
        self.b=self.j['front'][0]
        self.b.update(stage='complete',status='complete')
    def add(self,t):
        return self.e.add(self.j,t,t,self.b['id'],'来自评论',edge(row(t),t))
    def test_citation_mandatory_and_dedup(self):
        r=row('免费Token',text='可以直接用中转站。WorkBuddy 有免费积分。')
        self.assertTrue({'中转站','WorkBuddy'}<={x[0] for x in frontier.candidates([r])})
        got=self.e.route(self.j,self.b,[dict(id=1,term='WorkBuddy'),dict(id=1,term='不存在的内容'),dict(id=1,term='workbuddy')],{'1':r})
        self.assertEqual(1,got)
        self.assertEqual('WorkBuddy',self.j['front'][-1]['q'])
        self.assertIsNone(self.e.choose(self.j))
    def test_unspoken_mechanism_has_separate_quote_question_and_public_search(self):
        import lead_value
        quote='降雨过后井水要到第三天才变浑'
        event=row('井水',text='住户反馈，'+quote+'，后来就恢复了。')
        suggestion=dict(id='1',term='地下水滞后效应',quote=quote,query='降水 地下水 响应滞后',
                        question='降水入渗需要多久才能影响地下水？',why='核实延迟原因')
        for patch in [dict(quote='并不存在的句子'),dict(quote='第三天'),dict(query='password=hidden'),
                      dict(query='联系 abc@example.net'),dict(query='密钥：危险'),dict(question=None),dict(id=8)]:
            self.assertEqual(0,self.e.route(self.j,self.b,[{**suggestion,**patch}],{'1':event}))
        self.assertEqual(1,self.e.route(self.j,self.b,[suggestion],{'1':event}))
        x=self.j['front'][-1]
        self.assertEqual(x['status'],'review')
        self.assertTrue(x['hypothesis'])
        self.assertEqual(x['ref']['quote'],quote)
        self.assertEqual(x['inquiry']['question'],suggestion['question'])
        self.assertEqual(lead_value.term_for(x),suggestion['query'])
        self.assertEqual(x['q'],suggestion['query'])
        self.assertIn('响应滞后',lead_value.snippet(dict(event,body='地下水位响应滞后于降水'),x['q'],False)['quote'])
        self.assertIsNone(lead_value.snippet(dict(event,body='预报降水量'),x['q'],False))
        self.assertEqual(self.e.rating_input(self.j,[x],'')['candidates'][0]['inquiry'],x['inquiry'])

    def test_enrich_extracted_name_without_overwriting_manual_query(self):
        r=row('红树林')
        a=self.add('红树林')
        suggestion=dict(term='红树林',query='红树林 消浪高度',id=1)
        self.assertEqual(0,self.e.route(self.j,self.b,[suggestion],{'1':r}))
        self.assertEqual(a['q'],suggestion['query'])
        a.update(manual=True,q='人工研究方向')
        self.e.route(self.j,self.b,[suggestion],{'1':r})
        self.assertEqual(a['q'],'人工研究方向')

    def test_relevance_and_global_order(self):
        self.e.team.policy['enabled']=False  # legacy lane when collaboration is disabled
        items=[self.add(t) for t in ['中转站','WorkBuddy','相邻概念','无关项','不确定']]
        result=dict(value={'items':[dict(id=i,relation=r,scores=[v]*7,cost=2,gap='clear' if r!='unclear' else 'meaning',reason='route') for i,(r,v) in enumerate(
            [('direct',4),('direct',5),('adjacent',3),('none',1),('unclear',1)],1)]})
        with patch.object(model_bridge,'run',return_value=result):
            self.e.inspect(self.j,items,self.e.signature,self.e.interest)
        self.assertEqual([x['status'] for x in items],['ready','ready','ready','archive','ready'])
        self.assertEqual('world',items[2]['scope'])
        self.assertEqual('preview',self.e.choose(self.j)['stage'])
        # Without a director plan the older equally eligible branch wins, even at a lower score.
        self.assertEqual('中转站',self.e.choose(self.j,'study')['label'])
        second=self.e.launch('topic_2','开发工具',dict(ai=True),True)
        second['front'][0].update(status='complete')
        child=self.e.add(second,'新的技术','新的技术',second['front'][0]['id'],'注释',edge(row('新的技术'),'新的技术'))
        child.update(status='ready',relation='adjacent',value=5,priority=10)
        self.e.scope(second)
        self.assertGreater(self.e.rank(second,child),self.e.rank(self.j,items[1]))
        self.e.set_interest('环境与城市')
        self.assertEqual('review',items[2]['status'])
        self.assertIsNone(self.e.choose(self.j))
    def test_no_fallback_if_model_fails_or_budget_exhausted(self):
        b=self.add('WorkBuddy')
        with patch.object(model_bridge,'run',return_value={'error':'未完成'}):
            self.e.inspect(self.j,[b],self.e.signature,self.e.interest)
        self.assertIsNone(self.e.choose(self.j))
        with patch.object(model_bridge,'run',return_value={'error':'额度不足'}):
            self.e.inspect(self.j,[b],self.e.signature,self.e.interest)
        self.assertEqual('quota',self.j['status'])
        self.assertGreater(self.j['delay'],now())
    def test_concurrent_three_distinct_targets(self):
        self.e.team.policy['enabled']=False  # exercise dispatch of an already approved queue
        gate=threading.Barrier(3,timeout=3)
        seen=set()
        def step(j,b):
            seen.add(b['q']);gate.wait();b['status']='complete'
        for term in ['中转站','WorkBuddy','号池','第四条']:
            b=self.add(term)
            b.update(status='ready',value=3 if term=='第四条' else 5,relation='adjacent' if term=='号池' else 'direct')
        self.e.scope(self.j)
        with patch.object(self.e,'advance',step):
            self.e.dispatch()
            # The offline director leaves the queue intact and wakes the next dispatch cycle.
            if self.e.filters:
                self.e.filters.result(4)
                self.e.dispatch()
            for f in self.e.live.values():f.result(4)
        self.assertEqual(seen,{'中转站','WorkBuddy','号池'})
        self.assertEqual(self.e.choose(self.j)['q'],'第四条')
    def test_resume_and_citation_guard(self):
        a=self.add('WorkBuddy');a.update(status='running',stage='search',rnd=4,done=['zhihu'],value=4,relation='direct')
        self.e.save(self.j)
        other=Frontier(self.temp.name);self.addCleanup(other.close)
        other.set_interest(self.e.interest)
        x=other.choose(other.jobs['topic_1'])
        self.assertEqual(x['done'],['zhihu']);self.assertEqual(x['rnd'],4)
        data=verification.sample([row('WorkBuddy')],'WorkBuddy')
        self.assertFalse(verification.cite([dict(id=1,quote='没有逐字出处的结论')],{'1':data[0]}))
        a=dict(data[0],quote=data[0]['text'])
        self.assertFalse(verification.independent(a,dict(a,source='zhihu')))
    def test_partial_support_does_not_prove_whole_claim(self):
        docs=[row('A','bilibili','第一种工具两个月后免费，第二种工具限制次数'),row('B','zhihu','我只测试了第二款软件，最多调用五次')]
        index={str(i):r for i,r in enumerate(verification.sample(docs,'工具'),1)}
        refs=[{'id':i,'quote':x['text']} for i,x in index.items()]
        review=dict(independent=True,support=refs,full_support_ids=[1])
        self.assertEqual(verification.verdict({},review,index)['state'],'部分印证')
        review['full_support_ids']=[1,2]
        self.assertEqual(verification.verdict({},review,index)['state'],'有独立印证')
    def test_foreign_adapters_disabled_by_default(self):
        self.assertEqual(set(live_sources.ABROAD).intersection(frontier.choices({})['sites']),{'github'})
        with patch.object(live_sources.open_readers.accounts,'FILE',Path(self.temp.name)/'fixture.dpapi'), \
                patch.object(self.e.reader,'action') as action:
            for site,id in [('youtube','abc12345678'),('reddit','abc012')]:
                def fake(op,args,folder):
                    live_sources.vine.validate_action(op,args)
                    return {},[dict(row('节目主题',site),uid=op,thread=id,kind='snippet' if op.endswith('search') else 'comment')],''
                action.side_effect=fake
                results=self.e.reader.fetch(site,'节目主题',{},lambda:True,lambda s:None)
                self.assertTrue(results['rows'])
                self.assertFalse(any(x['kind']=='snippet' for x in results['rows']))
if __name__=='__main__':unittest.main()

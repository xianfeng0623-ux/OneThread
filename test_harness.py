"""Real smolagents execution with a scripted model and an in-memory public research library."""
import contextlib
import json
import sqlite3
import threading
import unittest
from unittest.mock import Mock,patch
import frontier
import shiwen_agent as agent
from workspace_reads import lookup
from test_workspace_agent import workspace,propose


class Harness(unittest.TestCase):
    def setUp(self):
        self.body=workspace()
        self.work=self.body['data']['_workbench']
        self.e=e=object.__new__(frontier.Frontier)
        e.lock=threading.RLock()
        e.prefs={'sites':['bilibili']}
        def make(i):
            return dict(id=str(i),priority=i,label=f'节水分支{i}',parent=str(i-1),stage='preview',status='ready',scope='map',
                created=i,rnd=0,rating=dict(tier='A',points=55,priority=i,features={},investigation='装置怎样节水'),
                ref=dict(key='doc1',source='bilibili',quote='收集雨水',url='https://www.bilibili.com/video/demo'))
        leads=[make(i) for i in range(1,37)]
        leads[2]['status']='archive'
        leads[-1]['ref']['source']='qq'
        leads[-1]['label']='隐藏对象'
        e.jobs={'m1':dict(id='m1',topic='节水',status='paused',track=True,round=3,
            cfg=dict(sites=['bilibili','qq']),front=leads,findings=[
                dict(id='f1',route='5',name='收集雨水',statement='存在争议',state='待核实',support=[leads[1]['ref']],against=[leads[3]['ref']])])}
        @contextlib.contextmanager
        def con():
            with contextlib.closing(sqlite3.connect(':memory:')) as c:
                c.executescript('create table docs(id text,body text);create table members(job text,doc text);')
                for job,key,site,txt in [('m1','doc1','bilibili','雨水样本'),('m1','doc2','qq','雨水私密'),('m2','doc3','bilibili','雨水其他')]:
                    c.execute('insert into members values (?,?)',(job,key))
                    c.execute('insert into docs values (?,?)',(key,json.dumps(dict(source=site,body=txt,title=txt,kind='comment'))))
                yield c
        e.con=con

    def read(self,action,**params):
        return lookup(dict(action=action,**params),self.work,{},self.e)

    def test_scoped_progress(self):
        import io,chat_progress
        for enabled in (False,True):
            handler=Mock(wfile=io.BytesIO())
            with chat_progress.stream(handler,enabled) as publish:
                chat_progress.progress({'choices':[{'delta':{'reasoning_summary':'临时摘要'}}]},publish)
                ask=Mock(side_effect=[propose('list_jobs'),propose('read_queue'),dict(value=dict(answer='完成'))])
                agent.run_agent(self.body,ask,self.e)
            self.assertIsNone(chat_progress.current())
            events=[json.loads(v) for v in handler.wfile.getvalue().splitlines()]
            self.assertEqual(sum(v['event']=='thinking' for v in events),int(enabled))
            self.assertEqual([v['event'] for v in events if v['event']!='thinking'],['tool','read']*2)
            self.assertFalse(any('params' in v for v in events))

    def test_parallel_and_chained_reads(self):
        ask=Mock(side_effect=[
            dict(value=dict(tools=[dict(action='list_jobs'),dict(action='read_queue',offset=20)])),
            propose('read_score',route='3'),propose('read_original',doc='doc1'),
            propose('trace_lead',route='3'),propose('read_finding',finding='f1'),
            dict(value=dict(answer='存在争议'))])
        result=agent.run_agent(self.body,ask,self.e)['value']
        data=ask.call_args.args[0]['data']
        self.assertEqual(len(result['steps']),6)
        self.assertEqual(result['answer'],'存在争议')
        self.assertEqual(data['toolResults'][1]['items'][0]['rank'],21)
        self.assertEqual(data['toolResults'][2]['items'][0]['status'],'archive')
        self.assertEqual(data['toolResults'][3]['items'][0]['text'],'雨水样本')
        self.assertEqual(len(data['toolResults'][4]['items'][0]['path']),3)
        self.assertTrue(data['toolResults'][5]['items'][0]['against'])
        self.assertNotIn('隐藏对象',str(ask.call_args_list))
        self.assertNotIn('read_memory',data['availableReads'])
        self.assertNotIn('_workbench',data)
        self.assertEqual(len(result['readSources']),1)

    def test_room_source_and_permission_boundaries(self):
        self.assertEqual(self.read('search_originals',query='雨水')['count'],1)
        for key in ('doc2','doc3'):
            self.assertEqual(self.read('read_original',doc=key)['count'],0)
        self.assertEqual(self.read('read_queue',id='m2')['count'],0)
        self.assertEqual(self.read('read_score',route='36')['count'],0)
        self.assertEqual(self.read('read_queue')['count'],34)
        self.assertEqual(len(self.read('compare_leads',routes=['1','4'])['items']),2)
        self.assertTrue(self.read('list_disputes')['items'])
        self.assertEqual(self.read('read_study')['items'][0]['waiting'],34)

    def test_study_room_cannot_expand_its_own_scope(self):
        self.body['room']='m2'
        self.work['library'][0]['job']='m1'
        ask=Mock(side_effect=[dict(value=dict(tools=[dict(action=k) for k in ('list_jobs','list_maps','read_queue','search_library')])),
                              dict(value=dict(answer='done'))])
        agent.run_agent(self.body,ask,self.e)
        results=ask.call_args.args[0]['data']['toolResults']
        self.assertEqual([r['count'] for r in results],[0,0,0,1])
        self.assertEqual(results[-1]['items'][0]['ref'],'p2')

    def test_network_results_can_be_compared_without_second_search(self):
        self.work['publicReceipt']=dict(records=[dict(id='web1',source='github',kind='post',title='新材料',quote='说明')])
        ask=Mock(side_effect=[propose('list_jobs'),dict(value=dict(answer='对照'))])
        result=agent.run_agent(self.body,ask,self.e)['value']
        self.assertEqual(ask.call_args_list[0].args[0]['data']['availableActions'],{})
        self.assertEqual(len(result['steps']),2)
        self.assertEqual(result['readRefs'],['web1'])

    def test_unauthorized_and_mixed_calls_cannot_write(self):
        for tool in ('shell','read_memory','remove_node','search'):
            ask=Mock(return_value=dict(value=dict(tools=[dict(action='list_jobs'),dict(action=tool)],answer='已完成')))
            with patch('shiwen_agent.lookup') as fn:
                out=agent.run_agent(self.body,ask,self.e)['value']
                fn.assert_not_called()
            self.assertNotIn('tool',out)
            self.assertIn('未修改',out['answer'])

    def test_proposals_do_not_apply_and_no_memory_leaks(self):
        ask=Mock(side_effect=[propose('list_jobs'),propose('draft_note',desc='只是草稿')])
        result=agent.run_agent(self.body,ask,self.e)['value']
        self.assertEqual(result['tool']['desc'],'只是草稿')
        self.assertIn('尚未保存',result['answer'])
        self.assertEqual(self.e.jobs['m1']['status'],'paused')
        ask=Mock(return_value=dict(value=dict(answer='新会话')))
        agent.run_agent(self.body,ask,self.e)
        self.assertFalse(ask.call_args.args[0]['data']['toolResults'])

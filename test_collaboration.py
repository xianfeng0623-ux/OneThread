"""Exercise the real scheduler and SQLite state. No provider or site traffic."""
import tempfile
import threading
import unittest
import contextlib
from pathlib import Path
from unittest.mock import patch

import research_api  # Registers desktop roles.
import model_bridge as model
from collaboration import NAMES,evidence
from frontier import Frontier,edge
from verification import sample

def source():
    return dict(source='bilibili',thread='123',uid='xyz',title='森林记录方法',kind='comment',
        body='本期手记提到观察站可以用于复核林冠高度。',url='https://example.invalid/tree')

def seed(engine):
    j=engine.launch('forest','如何记录森林变化',dict(ai=True,sites=['bilibili','zhihu']),False)
    engine.rescreen(j)
    root=j['front'][0];root.update(stage='complete',status='complete',rnd=1)
    b=engine.add(j,'林冠高度','林冠高度',root['id'],'原文',edge(source(),'林冠高度'))
    b.update(status='complete',stage='complete',rnd=2,relation='direct')
    j.update(round=2,runs=2)
    ref=sample([source()],'高度')[0];ref.update(quote=source()['body'])
    j['findings'].append(dict(id='fact',name='林冠高度',route=b['id'],statement='记录林冠高度',
        support=[ref],against=[],relevance='direct',state='待核实'))
    engine.save(j)
    return j

class TeamTests(unittest.TestCase):
    def setUp(self):
        self.stack=contextlib.ExitStack();self.addCleanup(self.stack.close)
        self.root=Path(self.stack.enter_context(tempfile.TemporaryDirectory(dir=Path(__file__).parent/'runtime')))
        self.stack.enter_context(patch.object(model,'LEDGER',self.root/'usage.sqlite'))
        self.model=self.stack.enter_context(patch.object(model,'run',side_effect=AssertionError('unexpected call')))
        self.stack.enter_context(patch.object(Frontier,'schedule_links',return_value=None))
        self.stack.enter_context(patch.object(Frontier,'link_pending',return_value=False))
        self.stack.enter_context(patch.object(Frontier,'read_site',side_effect=AssertionError('unexpected search')))
        self.open()
        self.j=seed(self.e)
    def open(self):
        self.e=Frontier(self.root);self.stack.callback(self.e.close)
        self.e.set_interest('生态研究')
        self.c=self.e.team
    def advance(self):
        self.e.dispatch()
        for future in list(self.e.live.values()):future.result(timeout=5)
    def test_parallel_delegation_reply_and_synthesis(self):
        barrier=threading.Barrier(2)
        calls=[]
        def fake(role,data,limit):
            self.assertTrue(model.reserve(role,limit)[1])
            calls.append(role)
            if role=='director' and not data['responses']:
                return dict(value={'report':'需要两个视角','_team':{'remember':'主管的私有笔记','tasks':[
                  {'to':'study_lead','goal':'找出可查证的方法'},{'to':'knowledge_lead','goal':'归纳尚未核实的部分'}]}})
            if role=='director':
                self.assertEqual(len(data['responses']),2)
                self.assertTrue(any(m['kind']=='reply' for m in data['_crew']['inbox']))
                self.assertIn('主管的私有笔记',str(data['_crew']['memory']))
                return dict(value={'report':'两项工作已汇总','refs':['e1','fake'],'leads':[
                    {'term':'不存在的对象','evidence':'e1'},{'term':'观察站','evidence':'e1'}]})
            barrier.wait(timeout=3)
            self.assertNotIn('主管的私有笔记',str(data))
            self.assertIn('林冠高度',str(data['_crew']['knowledge']))
            return dict(value={'report':role+'完成核查','refs':['e1'],'_team':{'tasks':[{'to':'director','goal':'不得循环派工'}]}})
        self.model.side_effect=fake
        # Exercise real delegation without coupling a 5 s scheduling check to
        # first-time loading of the optional local embedding worker.
        with patch('memory_bridge.recall', return_value=None):
            for _ in range(3):self.advance()
        state=self.c.inspect(self.j,'')
        self.assertCountEqual(calls,['director','knowledge_lead','study_lead','director'])
        self.assertTrue(all(t['status']=='done' for t in state['tasks']),state['tasks'])
        self.assertEqual(state['reports'][-1]['refs'],['fact'])
        self.assertEqual([b['label'] for b in self.j['front'][2:]],['观察站'])
        self.assertEqual(self.j['front'][-1]['status'],'review')
        self.assertEqual(model.budget(500)['study'],4)
        self.assertCountEqual([m['sender'] for m in state['messages'] if m['kind']=='reply'],['study_lead','knowledge_lead'])
    def test_restart_private_role_and_room_boundaries(self):
        self.assertEqual(set(NAMES),set(model.PROMPTS))
        self.model.side_effect=lambda *a:dict(value={'summary':'公开摘要','_team':{'remember':'已核查甲方法',
            'messages':[dict(to='audit',text='请查乙来源')]}})
        result=self.c.call('mine',{},500,j=self.j)
        self.assertNotIn('_team',result['value'])
        self.c.command(dict(op='team-pin',role='mine',id=self.j['id'],text='长期备注'))
        self.e.close();self.open()
        j=self.e.jobs['forest']
        other=self.e.launch('lake','记录湖泊',dict(ai=True,sites=['bilibili']),False)
        a=self.c.view(j,'','mine',{},'甲方法');b=self.c.view(j,'','audit',{},'甲方法')
        self.assertIn('已核查甲方法',str(a));self.assertIn('长期备注',str(a))
        self.assertNotIn('长期备注',str(b));self.assertEqual(b['inbox'][0]['text'],'请查乙来源')
        self.assertNotIn('已核查甲方法',str(self.c.view(other,'','mine',{},'甲方法')))
        self.c.command(dict(op='team-forget',role='mine',id='forest'))
        self.assertNotIn('mine',self.c.inspect(j,'')['roles'])
    def test_no_qq_or_disabled_platform_in_context(self):
        self.j['private']=[{'text':'私聊正文'}]
        for site in ('qq','reddit'):
            row=self.j['findings'][0]['support'][0]
            row['source']=site
            self.assertEqual(evidence(self.j)[0],[])
            self.assertNotIn('私聊正文',str(self.c.view(self.j,'','director',{},'')))
    def test_scope_withdrawal_covers_experience_mail_and_pending_sessions(self):
        from collaboration import protect_sources
        task=self.c.enqueue(self.j,'user','mine','观察林地')
        board=self.j['team']
        self.c.remember(self.j,'',board,'mine','森林观测',{},dict(summary='先看雨季'),
                        dict(remember='观察气候分区',messages=[dict(to='audit',text='复查气候分区')]),True)
        self.assertIn('气候分区',str(self.c.view(self.j,'','audit',{},'')['inbox']))
        board['roles']['mine']['memory'][0].pop('sources')
        protect_sources(self.j,['zhihu'])
        self.j['cfg']['sites']=['zhihu']
        self.assertEqual(task['status'],'paused')
        self.assertIsNone(self.c.choice(self.j))
        self.assertNotIn('林冠高度',str(self.c.view(self.j,'','audit',{},'')['study']))
        self.assertNotIn('气候分区',str(self.c.view(self.j,'','audit',{},'')['inbox']))
        self.assertEqual(self.c.view(self.j,'','mine',{},'')['memory'],[])
        self.assertEqual(self.c.view(self.j,'','mine',{},'')['recent'],[])
        self.j['cfg']['sites']=['bilibili','zhihu']
        self.assertEqual(task['status'],'paused')
        self.assertTrue(self.c.view(self.j,'','mine',{},'')['memory'])

    def test_delegated_semantic_recall_only_distilled_role_experience(self):
        from collaboration import learn
        task=self.c.enqueue(self.j,'user','mine','测量高度')
        board=self.j['team']
        learn(board,'mine','高度','原会话临时记录','垂直观测',task,self.j)
        learn(board,'audit','高度','其他角色记录','独立核验',task,self.j)
        self.model.side_effect=lambda *a:dict(value=dict(report='汇总测量结果'))
        with patch('memory_bridge.recall',return_value=[(0,.9)]) as recall:
            self.c.prepare(self.j,task)
            self.c.execute(self.j,task)
            recall.assert_called_once_with('测量高度',['高度 垂直观测'])
        self.assertEqual(task['status'],'done')
        self.assertIn('垂直观测',str(self.model.call_args.args[1]['_crew']['memory']))

    def test_lease_recovery_and_stop(self):
        self.c.plan(self.j);t=self.j['team']['tasks'][0]
        self.c.prepare(self.j,t)
        self.e.close();self.open()
        j=self.e.jobs['forest']
        self.assertEqual(self.c.choice(j)['id'],t['id'])
        self.c.command(dict(op='team-stop',task=t['id'],id='forest'))
        self.assertFalse(self.c.pending(j))
    def test_limits_and_duplicate_rejection(self):
        self.c.configure({'enabled':True,'limit':2})
        self.assertTrue(self.c.enqueue(self.j,'director','audit','核查来源'))
        self.assertFalse(self.c.enqueue(self.j,'director','audit','核查来源'))
        self.assertFalse(self.c.enqueue(self.j,'director','chat','请读取聊天记录'))
        self.assertTrue(self.c.enqueue(self.j,'director','plan','研究变化'))
        self.assertFalse(self.c.enqueue(self.j,'director','mine','补充观点'))
        self.c.configure({'enabled':False,'limit':6})
        self.assertFalse(self.c.pending(self.j))
        self.assertFalse(self.c.choice(self.j))
    def test_shared_child_waits_and_reports_to_both_sessions(self):
        self.c.configure({'enabled':True,'limit':6})
        a=self.c.enqueue(self.j,'user','study_lead','调查区域面积的演变')
        b=self.c.enqueue(self.j,'user','world_lead','比较各地森林的变化')
        seen={}
        def answer(role,data,limit):
            if role=='mine':
                return dict(value=dict(report='根据一手清单核对了年度变化'))
            if data['responses']:
                seen[role]=data['responses']
                return dict(value=dict(report='已单独汇总'))
            return dict(value=dict(report='需要再查',_team=dict(tasks=[dict(to='mine',goal='查找林地面积官方统计原文')])))
        self.model.side_effect=answer
        self.advance()
        child=next(t for t in self.j['team']['tasks'] if t['role']=='mine')
        self.assertEqual(len(child['subscribers']),1)
        self.action(child,'pause')
        self.advance()
        self.assertEqual(seen,{})
        self.action(child,'resume')
        self.advance()
        self.advance()
        self.assertEqual(set(seen),{'study_lead','world_lead'})
        for responses in seen.values():
            self.assertEqual([v['reply'] for v in responses],['根据一手清单核对了年度变化'])
        self.assertEqual(self.model.call_count,5,[(v.args[0],v.args[1].get('goal')) for v in self.model.call_args_list])
        self.assertIn('synthesis',a)
        self.assertIn('synthesis',b)

    def test_paused_request_stays_held_across_cycles_without_blocking_other_work(self):
        request=self.c.enqueue(self.j,'user','audit','核对原始林地年度清单')
        self.action(request,'pause')
        self.j['team']['cycle']+=1
        self.assertFalse(self.c.enqueue(self.j,'director','audit',request['goal']))
        self.assertFalse(self.c.enqueue(self.j,'director','mine',request['goal']))
        separate=self.c.enqueue(self.j,'user','mine','查阅官方采样方法')
        self.assertEqual(self.c.choice(self.j)['id'],separate['id'])
        self.assertEqual(request['status'],'paused')

    def test_inferred_question_from_real_quote_only(self):
        t=self.c.enqueue(self.j,'user','mine','核实测量偏差')
        self.model.side_effect=lambda *a:dict(value=dict(report='观察方法尚需核对',leads=[
            dict(term='测量偏差',question='人工测量的误差有多大？',query='树冠 人工测量 偏差',evidence='e1',quote='观察站可以用于复核林冠高度'),
            dict(term='虚构机制',question='错误引文',evidence='e1',quote='正文没有这一段话')]))
        self.advance()
        self.assertEqual(len(t['leads']),1)
        b=self.j['front'][-1]
        self.assertEqual(b['q'],'树冠 人工测量 偏差')
        self.assertEqual(b['ref']['quote'],'观察站可以用于复核林冠高度')
        self.assertTrue(b['hypothesis'])

    def test_never_run_when_quota_empty(self):
        model.configure(1,0);model.reserve('scout',1)
        self.advance();self.model.assert_not_called()
        self.assertEqual(self.j['status'],'quota')
    def test_conversation_is_independent(self):
        self.model.side_effect=lambda *a,**kw:dict(value={'answer':'答复','_team':{'remember':'私人备注','tasks':[{'to':'mine','goal':'不应自动派发'}]}})
        body=dict(kind='chat',data={'question':'林冠高度'},room='forest',limit=500,allowNotes=True)
        self.c.web(body)
        self.c.web(dict(body,room='lake'))
        self.assertNotIn('私人备注',str(self.model.call_args.args))
        self.c.web(body)
        self.assertIn('私人备注',str(self.model.call_args.args))
        self.c.web(dict(body,allowNotes=False))
        self.assertNotIn('私人备注',str(self.model.call_args.args))
        self.assertFalse(self.c.pending(self.j))
        self.assertNotIn('私人备注',str(self.c.inspect(self.j,'')))
    def test_discard_in_flight_reply_after_pause(self):
        self.c.plan(self.j);t=self.j['team']['tasks'][0];self.c.prepare(self.j,t)
        def fake(*a):
            self.j['status']='paused'
            return {'value':{'report':'应丢弃'}}
        self.model.side_effect=fake
        self.c.execute(self.j,t)
        self.assertEqual(t['status'],'ready')
        self.assertEqual(self.j['team']['reports'],[])
    def test_nested_assignment_only_merges_finished_work(self):
        calls=[]
        def fake(role,data,limit):
            calls.append(role)
            if data['responses']:
                if role=='study_lead':
                    self.assertEqual(data['responses'][0]['reply'],'专员已核对')
                    return dict(value=dict(report='主管综合了专员意见'))
                self.assertEqual(data['responses'][0]['reply'],'主管综合了专员意见')
                return dict(value=dict(report='总管收到最终答复'))
            if role=='audit':return dict(value=dict(report='专员已核对'))
            to='study_lead' if role=='director' else 'audit'
            return dict(value=dict(report='先交给专员',_team=dict(tasks=[dict(to=to,goal='核对原文和时间范围')])))
        self.model.side_effect=fake
        for _ in range(5):self.advance()
        self.assertEqual(calls,['director','study_lead','audit','study_lead','director'])
        self.assertEqual(self.j['team']['reports'][-1]['text'],'总管收到最终答复')
    def test_share_public_knowledge_only_from_permitted_projects(self):
        other=self.e.launch('other','林冠高度的记录',dict(ai=True,sites=['bilibili']),False)
        self.assertTrue(self.c.shared(other,'林冠高度'))
        self.j['status']='paused'
        self.assertTrue(self.c.shared(other,'林冠高度'))
        self.j['status']='running';self.j['cfg']['sites']=['zhihu']
        self.assertEqual(self.c.shared(other,'林冠高度'),[])
    def test_first_turn_without_a_followup_never_calls_supervisor(self):
        self.j['front']=self.j['front'][:1]
        self.j['findings'][0]['route']=self.j['front'][0]['id']
        self.advance()
        self.model.assert_not_called()
    def test_denied_semantic_permission_blocks_delegation(self):
        self.e.can_semantic=False
        self.assertFalse(self.c.enqueue(self.j,'director','mind_sort','请分类这些资料'))
        self.assertNotIn('atlas',self.c.view(self.j,'','director',{},'')['peers'])
    def test_recovery_after_model_error_is_bounded(self):
        self.model.side_effect=lambda *a:dict(error='格式错误')
        self.advance();self.assertTrue(self.c.pending(self.j))
        self.j['team']['tasks'][0]['delay']=0
        self.advance();self.assertFalse(self.c.pending(self.j))
        self.advance()
        self.assertEqual(self.model.call_count,2)



    def action(self,task,op,**data):
        with self.e.lock:
            return self.c.command(dict(id='forest',task=task['id'],op='team-'+op,**data))

    def test_same_role_pause_resume_and_late_answer(self):
        first=self.c.enqueue(self.j,'user','mine','统计树木生长年限',5)
        second=self.c.enqueue(self.j,'user','mine','测量根系吸水速度',5)
        entered=threading.Barrier(3)
        release=threading.Event()
        def waiting(role,data,limit):
            entered.wait(timeout=4)
            release.wait(timeout=4)
            return {'value':{'report':'迟到的答复' if '年限' in data['goal'] else '另一项完成'}}
        self.model.side_effect=waiting
        self.e.dispatch()
        try:
            entered.wait(timeout=4)
            self.assertEqual([first['status'],second['status']],['running','running'])
            self.action(first,'pause')
            self.assertEqual(second['status'],'running')
            self.action(first,'resume')
            self.assertFalse(self.c.choice(self.j))
        finally:release.set()
        for f in self.e.live.values():f.result(timeout=5)
        self.assertEqual(first['status'],'ready')
        self.assertEqual(second['status'],'done')
        self.assertNotIn('迟到的答复',str(self.j['team']))
        self.model.side_effect=lambda *a:dict(value=dict(report='恢复后的答复'))
        self.advance()
        self.assertEqual(first['report'],'恢复后的答复')
        self.assertEqual(self.model.call_count,3)

    def test_isolated_thread_with_explicit_experience_and_followup(self):
        first=self.c.enqueue(self.j,'user','mine','记录树冠冠幅')
        self.model.side_effect=lambda *a:dict(value=dict(report='原会话的公开答复',
            _team=dict(remember='测量前确认单位')))
        self.advance()
        next_task=self.c.enqueue(self.j,'user','mine','提取苔藓的分布条件')
        ctx=self.c.view(self.j,'','mine',{},'分布',next_task)
        self.assertEqual(ctx['recent'],[])
        self.assertIn('测量前确认单位',str(ctx['memory']))
        self.assertNotIn('原会话的公开答复',str(ctx['memory']))
        self.assertNotIn(first['goal'],str(ctx['inbox']))
        self.assertIn('原会话的公开答复',str(ctx['updates']))
        self.action(first,'follow',goal='说明冠幅测量误差')
        follow=self.j['team']['tasks'][-1]
        self.assertEqual(follow['turn'],2)
        self.assertEqual(follow['session'],first['session'])
        self.assertNotEqual(follow['session'],next_task['session'])
        self.assertIn('原会话的公开答复',str(self.c.view(self.j,'','mine',{},'测量',follow)['recent']))
        with self.assertRaises(ValueError):self.action(first,'follow',goal='再次提交过时请求')

    def test_saved_pause_during_lookup_and_restart(self):
        t=self.c.enqueue(self.j,'user','audit','核实观测时间')
        self.c.prepare(self.j,t)
        self.model.side_effect=lambda *a:dict(value={'_lookup':dict(query='森林观测',kind='全部')})
        def stop(*args,**kw):
            if kw.get('vector') is not False:self.action(t,'pause')
            return dict(items=[])
        import research_space
        with patch.object(research_space,'search',side_effect=stop):
            self.c.execute(self.j,t)
        self.assertEqual(t['status'],'paused')
        self.assertEqual(t['lookups'][0]['query'],'森林观测')
        self.e.close();self.open();self.j=self.e.jobs['forest']
        t=self.j['team']['tasks'][0]
        self.assertIsNone(self.c.choice(self.j))
        self.j['status']='paused'
        with self.assertRaises(ValueError):self.action(t,'resume')
        self.assertEqual(self.j['status'],'paused')
        self.j['status']='running'
        self.action(t,'resume')
        self.model.side_effect=lambda *a:dict(value=dict(report='已核实'))
        with patch.object(research_space,'search',return_value=dict(items=[])):
            self.advance()
        self.assertEqual(self.model.call_count,2)
        self.assertEqual(self.model.call_args.args[1]['_crew']['lookups'][0]['query'],'森林观测')
        self.assertEqual(t['status'],'done')

    def test_all_five_core_roles_and_stop(self):
        state=self.c.command(dict(op='team',id='forest'))
        self.assertEqual({state['teamFor'][k] for k in state['workers']},set(state['teams']))
        t=self.c.enqueue(self.j,'user','guide_report','回答公开资料里的问题')
        self.action(t,'pause')
        self.action(t,'stop')
        self.assertEqual(t['status'],'cancelled')
        with self.assertRaises(ValueError):self.action(t,'resume')
        self.model.assert_not_called()

    def test_ordinary_routes_have_private_recent_context(self):
        first,second=self.j['front'][:2]
        self.model.side_effect=lambda *args:dict(value={'summary':'仅限当前分支的临时摘录',
                                                        '_team':dict(remember='使用同一季节的数据对比')})
        self.c.call('mine',{},500,j=self.j,route=first)
        a=self.c.view(self.j,'','mine',{},'森林',route=first)
        b=self.c.view(self.j,'','mine',{},'森林',route=second)
        self.assertIn('临时摘录',str(a['recent']))
        self.assertNotIn('临时摘录',str(b))
        self.assertIn('同一季节',str(b['memory']))
        self.assertNotIn('同一季节',str(self.c.view(self.j,'','audit',{},'森林',route=second)))
        second.update(status='held',userHold='running')
        self.assertEqual(self.c.inspect(self.j,'')['paths'][0]['status'],'paused')
        self.c.command(dict(op='team-forget',id='forest',role='mine'))
        self.assertNotIn('临时摘录',str(self.c.view(self.j,'','mine',{},'森林',route=first)))

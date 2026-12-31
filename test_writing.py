"""Offline tests with no gateway calls."""
import unittest
import briefing as b
import writing as w
import mind_sort as ms

class Writing(unittest.TestCase):
    def setUp(self):
        self.rows=[dict(key='a'+str(i),domain='交通',family='a' if i<3 else str(i),day='2026-01-02',
                        topic='单车',kind='评论',claim='同一用户的两次骑行',quotes=[dict(quote='第一次骑行')],stamp=str(i),origin=str(i))
                   for i in range(1,5)]

    def example(self):
        return dict(accept=True,title='一次骑行为什么收了两次费？',intro='一位用户称他还车后再次扫码，两次扫码留下了两笔记录。',
                    paragraphs=[dict(text='用户在同一天里还了两次车，可他认为这只是一次出门。要判断计费，得先把两段行程分开。这里的计费起点和骑车人心里的出发时间，可能并不一致。',refs=[1]),
                                dict(text='这段留言只写了归还后的扫码时间，没有给出完整的账单和归还记录，因此还不能确认收费出错。另一个读者若要复核，可以先找到两段记录各自的开始和结束时间。',refs=[1,2])])
    def test_source_boundary(self):
        a=self.example()
        item=b.checked(a,self.rows)
        self.assertEqual(item['origins'],2)
        pool={r['key']:r for r in self.rows}
        self.assertTrue(b.current(item,pool))
        pool['a1']['stamp']='changed'
        self.assertFalse(b.current(item,pool))
        for val in ([False],[True],[0],[5],[],['2'],[-1]):
            a['paragraphs'][1]['refs']=val
            self.assertIsNone(b.checked(a,self.rows))
        a=self.example();a['accept']=False
        self.assertIsNone(b.checked(a,self.rows))

    def test_diverse_and_ordered_review(self):
        roles=[]
        def ask(role,d):
            roles.append(role)
            if role=='brief_plan':
                return dict(topics=[dict(question='骑行中的不同费用',refs=[i,4] if i==3 else [i]) for i in [1,2,3,4]])
            if role=='brief_check' and len(d['sources'])==1:return {'accept':False}
            if role=='brief_finish':
                return {'accept':True,'evidence':[dict(paragraph=i,ref=k,quote='第一次骑行') for i,row in enumerate(d['draft']['paragraphs'],1) for k in row['refs']]}
            return self.example()
        issue=b.edition(self.rows,ask)
        self.assertEqual(len(issue['stories']),1)
        self.assertEqual(roles,['brief_plan','brief_write','brief_check','brief_write','brief_check','brief_finish'])
        state=b.empty()
        b.publish(state,issue);b.publish(state,issue)
        self.assertEqual(len(state['issues']),1)
        self.rows[-1]['day']='2025-02-01'
        with self.assertRaises(ValueError):b.edition(self.rows,ask)

    def test_qq_and_disabled_sources_never_participate(self):
        claim=dict(id='x',route='r',relevance='direct',name='例子',domain='交通',at=1,state='未核实',statement='公开条目',
                   support=[dict(source='bilibili',quote='材料')],against=[dict(source='qq',quote='私人消息')])
        job=dict(id="sample",cfg=dict(ai=True,sites=['bilibili','qq']),front=[dict(id='r',status='complete')],findings=[claim])
        self.assertFalse(b.library([], [job],['bilibili','qq']))
        claim['against']=[]
        self.assertFalse(b.library([], [job],[]))
        self.assertIn('onlinex',b.library([], [job],['bilibili']))

    def test_entry_review(self):
        def ask(role,d):
            if role=='mind_titles':
                return dict(items=[dict(id=z['id'],title='骑行记在谁的账上',text='用户说他还车后又开了锁，得先查看订单时间。') for z in d['cards']])
            self.assertEqual(role,'mind_proof')
            return dict(checked=[1,2],reject=[],fixes=[])
        self.assertEqual(b.introductions(self.rows[:2],ask)['a1']['stamp'],'1')
        with self.assertRaises(ValueError):b.introductions(self.rows,ask)

    def test_no_unchecked_titles_and_no_reclassification(self):
        doc=dict(cards=[dict(key='a',id=1,name='一趟骑行',kind='记录',text='用户骑了一趟',status='待核实')])
        plan=dict(groups=[dict(id=1,name='共享单车',sections={},answer='一名用户说他先还车然后又重新扫码骑行。',refs=['a'])],
                  types=dict(a='route'),paths=dict(a=[1,0]))
        def ask(role,**kwargs):
            if role=='titles':return dict(items=[dict(id=1,title='还车后又重新扫码',text='一名用户表示还车后他又扫码开锁骑行了。')])
            if role=='proof':return dict(checked=[1,2],reject=[],fixes=[])
            return dict(titles=[[1,'一个品牌就代表全体'],[2,'还车后重新扫码多了一笔订单']])
        w.edit_plan(plan,doc,ask)
        self.assertEqual(plan['groups'][0]['headline'],'共享单车')
        self.assertEqual(plan['copy']['a']['headline'],'还车后重新扫码多了一笔订单')
        self.assertEqual(doc['cards'][0]['name'],'一趟骑行')
        def invalid(role,**kw):
            if role=='headlines':return dict(titles=[[1,'这是不是标题？'],[2,'又一个标题吗？']])
            return ask(role,**kw)
        with self.assertRaises(ValueError):w.edit_plan(plan,doc,invalid)

    def test_scope_and_version(self):
        doc={'cards':[{'id':1,'name':'科研','quotes':['原始证据']}],'question':'范围'}
        self.assertEqual(ms.stamp(doc),ms.fingerprint({'cards':[{'id':1,'name':'科研'}],'question':'范围'}))
        self.assertIsNone(w.copy_item(dict(title='介绍',text='无依据')))
        self.assertFalse(w.text('https://example.org'))
        self.assertFalse(w.text('Bearer abcdefghijklmno'))


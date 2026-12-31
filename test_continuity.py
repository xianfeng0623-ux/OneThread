"""Offline regressions for corrections and follow-up reporting."""
from unittest import TestCase
from unittest.mock import Mock
from copy import deepcopy
import briefing as b,continuity as ct,route_editor as ed
from test_route_editor import card,doc,path,call
import test_quality

class ChangedSources(TestCase):
    def test_missing_member_of_combined_note(self):
        before=ed.compose(doc(card(1),card(2),card(3),card(4)),call(path([1,2,3]),path([4],'别的地方')))
        original=deepcopy(before)
        after=doc(card(1),card(3),card(4))
        self.assertEqual([1,3],[r['id'] for r in ed.changes(after,before)])
        new=path([1,3],gid=1,sid=1)
        new['items'][0]['text']='周六的预约办法尚待核实。'
        ask=call(new)
        v=ed.compose(after,ask,before)
        self.assertEqual(1,ed.cost(after,before))
        self.assertEqual(before,original)
        self.assertEqual(ask.call_args.args[1]['catalog'][0]['items'][0]['summary'],'')
        self.assertEqual(v['added'],0);self.assertEqual(v['rechecked'],2)
        self.assertEqual(v['updates'],[dict(kind='corrected',group=1,section=1)])
        self.assertEqual(v['groups'][1],before['groups'][1])
        self.assertEqual(v['groups'][0]['details']['1']['refs'],['c1','c3'])
        self.assertEqual(v['groups'][0]['details']['1']['answer'],new['items'][0]['text'])
        self.assertEqual(ed.cost(after,v),0)
    def test_fallback_and_partial_rebuild(self):
        a=ed.compose(doc(card(1)),call(path([1])))
        b=ed.compose(doc(card(1),card(2),card(3)),call(path([2,3],gid=1,sid=1)),a)
        nothing=Mock(side_effect=AssertionError)
        self.assertEqual(ed.compose(doc(card(1)),nothing,b)['groups'][0]['details'],a['groups'][0]['details'])
        self.assertEqual([r['id']for r in ed.changes(doc(card(1),card(3)),b)],[3])
    def test_quote_change_only(self):
        original=dict(card(1),quotes=[['support','bilibili','星期六可以预约']])
        a=ed.compose(doc(original,card(2)),call(path([1,2])))
        revision=dict(original,quotes=[['against','bilibili','本周不开放预约']])
        ask=call(path([1,2],gid=1,sid=1))
        updated=ed.compose(doc(revision,card(2)),ask,a)
        self.assertNotEqual(updated['version'],a['version'])
        self.assertEqual(ask.call_args.args[1]['cards'][0]['quotes'],revision['quotes'])
        self.assertEqual(updated['rechecked'],1)
        self.assertEqual(updated['updates'][0]['kind'],'corrected')
        self.assertEqual(ed.cost(doc(revision,card(2)),updated),0)
        del a['evidence']
        self.assertEqual(ed.cost(doc(original,card(2)),a),0)
    def test_end_of_dependency_chain(self):
        a=ed.compose(doc(card(1)),call(path([1])))
        b=ed.compose(doc(card(1),card(2)),call(path([2],gid=1,sid=1)),a)
        c=ed.compose(doc(card(1),card(2),card(3)),call(path([3],gid=1,sid=1)),b)
        self.assertEqual([r['id']for r in ed.changes(doc(card(2),card(3)),c)],[2,3])
        self.assertEqual([r['id']for r in ed.changes(doc(card(1),card(3)),c)],[3])

class Reporting(TestCase):
    def setUp(self):
        fixture=test_quality.EvidenceTests()
        fixture.setUp()
        self.rows=fixture.rows[:2]
        self.pool={r['key']:r for r in self.rows}
        self.draft=deepcopy(fixture.draft)
        self.verdict=deepcopy(fixture.approval)
        self.draft['paragraphs'][1]['refs']=[2]
        self.verdict['evidence'][1].update(ref=2,quote='码头第2班船仍未能出发')
        self.original=dict(key='a',title='早上的班船为什么没能出发？',text='第一班船没能出发。',paragraphs=[],refs={'1':'1'})
    def ask(self,role,data):
        if role=='brief_plan':
            if data.get('followup'):return dict(question='第二班船开出了吗？',refs=[1,2])
            return dict(topics=[dict(question='班车赶得上吗？',refs=[1])])
        return self.verdict if role=='brief_finish' else self.draft
    def test_followups_keep_parent(self):
        rows,stamp=ct.context(self.original,self.pool)
        self.assertEqual(len(rows),2)
        next_,n=ct.supplement(self.original,rows,self.ask)
        self.assertTrue(next_['audited']);self.assertLessEqual(n,6)
        self.assertEqual(next_['sources']['2']['role'],'补充')
        state=b.empty()
        b.publish(state,dict(id='issue',stories=[self.original]))
        frozen=deepcopy(state['issues'])
        b.attach(state,self.original,next_,stamp)
        self.assertEqual(state['issues'],frozen)
        self.assertEqual(state['followups']['a'][0]['parent'],'a')
        more,_=ct.context(self.original,self.pool,[next_])
        self.assertEqual(ct.supplement(self.original,more,Mock(side_effect=AssertionError)),(None,0))
        for i in range(14):b.publish(state,dict(id=str(i),stories=[]))
        self.assertNotIn('a',state['followups'])
    def test_only_new_or_only_old_invalid(self):
        rows,_=ct.context(self.original,self.pool)
        self.assertIsNone(ct.finish(dict(refs={'1':'a'}),rows))
        self.assertIsNone(ct.finish(dict(refs={'2':'b'}),rows))
        for ids in ([1],[2],[1,True],[1,3],[],[1,1]):
            try:
                story,n=ct.supplement(self.original,rows,Mock(return_value=dict(refs=ids,question='可以吗？')))
            except ValueError:continue
            self.assertIsNone(story);self.assertEqual(n,1)
    def test_cross_day(self):
        self.rows[1]['day']='2026-10-28'
        self.verdict['evidence'][0]['quote']='码头第2班船仍未能出发'
        self.verdict['evidence'][1]['quote']='码头第1班船仍未能出发'
        history=self.pool,[dict(stories=[self.original])]
        issue=b.edition(self.rows[1:],self.ask,history=history)
        story=issue['stories'][0]
        self.assertEqual(story['day'],'2026-10-28')
        self.assertEqual(story['sources']['1'],dict(role='往期',day='2026-10-27'))
        self.assertEqual(story['sources']['2']['role'],'当期')
        self.assertLessEqual(issue['requests'],16)
        self.draft['paragraphs'][0]['refs']=[2]
        self.verdict['evidence'][0].update(ref=2,quote='码头第1班船仍未能出发')
        with self.assertRaises(ValueError):b.edition(self.rows[1:],self.ask,history=history)
    def test_duplicate_or_stale_source(self):
        self.rows[1]['quotes']=self.rows[0]['quotes']
        rows,_=ct.context(self.original,self.pool)
        self.assertEqual(len(rows),1)
        self.rows[0]['stamp']='new'
        with self.assertRaises(ValueError):ct.context(self.original,self.pool)


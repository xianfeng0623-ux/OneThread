"""Offline publication gates. Test against literal excerpts, never the live ledger."""
from copy import deepcopy
from unittest import TestCase
import briefing as b, route_editor as routes
from test_route_editor import card,doc,call,path


class EvidenceTests(TestCase):
    def setUp(self):
        self.rows=[dict(key=str(i),stamp=str(i),origin=str(i),kind='评论',day='2026-10-27',
             family=str(i),domain='交通',topic='渡船',claim='交通',quotes=[dict(quote=f'码头第{i}班船仍未能出发')])for i in range(1,6)]
        self.draft=dict(accept=True,title='等船的人能赶上班车吗？',intro='一位读者提醒，车开得再早也要看船能不能靠岸。',
          paragraphs=[dict(text='早上在河边等着坐船去上班的人，即使已经按时到达码头，也可能错过对面车站提前开走的那趟班车。',refs=[1]),
                      dict(text='两张时刻表分别看都没有迟到，连起来看却有空当。核对通勤时间还得把船从这边出发和到对岸的时间放在一起看。',refs=[1])])
        self.approval=dict(accept=True,evidence=[dict(paragraph=i,ref=1,quote='码头第1班船仍未能出发')for i in (1,2)])
    def test_every_paragraph_needs_own_exact_excerpt(self):
        story=b.checked(self.draft,self.rows)
        self.assertIsNotNone(story)
        self.assertTrue(b.fact_pass(story,self.approval,self.rows)['audited'])
        for change in [dict(ref=2),dict(ref=True),dict(quote='码头第1班船未出发'),dict(paragraph=2),dict(paragraph=False)]:
            verdict=deepcopy(self.approval);verdict['evidence'][0].update(change)
            self.assertFalse(b.fact_pass(story,verdict,self.rows))
        verdict=deepcopy(self.approval);verdict['evidence'].pop()
        self.assertFalse(b.fact_pass(story,verdict,self.rows))
        self.assertFalse(b.fact_pass(story,dict(self.approval,accept=False),self.rows))
    def test_retry_with_feedback_and_never_publish_changed_text(self):
        calls=[]
        def ask(role,payload):
            calls.append(role)
            if role=='brief_plan':return dict(topics=[dict(question='怎样过河？',refs=[1])])
            if role=='brief_finish':
                if calls.count(role)==1:return dict(accept=False,reason='请区分靠岸与开船时间')
                return dict(self.approval,title='改写后的错误标题')
            if role=='brief_check' and calls.count(role)==2:self.assertIn('靠岸',payload['revision'])
            return self.draft
        issue=b.edition(self.rows[:1],ask)
        self.assertEqual(issue['requests'],6)
        self.assertEqual(issue['stories'][0]['title'],self.draft['title'])
        self.assertEqual(len(calls),6)
    def test_strict_budget_even_with_rejections(self):
        calls=[]
        def ask(role,data):
            calls.append(role)
            if role=='brief_plan':return dict(topics=[dict(question='怎样过河？',refs=[i]) for i in range(1,6)])
            return dict(accept=False) if role=='brief_finish' else self.draft
        with self.assertRaises(ValueError):b.edition(self.rows,ask)
        self.assertEqual(len(calls),16)
    def test_rewrite_must_pass_another_check(self):
        roles=[]
        repeated=deepcopy(self.draft)
        repeated['paragraphs'][1]['text']=repeated['paragraphs'][0]['text']+'换句话说，班车可能已经开走。'
        self.assertGreater(b.repetition(b.checked(repeated,self.rows)),.32)
        def ask(role,data):
            roles.append(role)
            if role=='brief_plan':return dict(topics=[dict(question='怎样过河？',refs=[1])])
            if role=='brief_finish':
                if roles.count(role)==1:return self.approval
                return dict(accept=False)
            if 'revision' in data:return self.draft
            return repeated
        issue=b.edition(self.rows[:1],ask)
        self.assertEqual(roles.count('brief_finish'),2)
        self.assertEqual(issue['stories'][0]['paragraphs'][1]['text'],repeated['paragraphs'][1]['text'])
        self.assertEqual(issue['requests'],6)
    def test_avoid_previously_seen_origin(self):
        pool={r['key']:r for r in self.rows}
        pool['2']['origin']=pool['1']['origin']
        self.assertEqual(set(b.unpublished(pool,[dict(stories=[dict(refs={'1':'t'})])])),{'3','4','5'})


class MapChanges(TestCase):
    def test_one_answer_and_three_kinds_of_changes(self):
        first=routes.compose(doc(card(1)),call(path([1])))
        new=path([2],gid=1,sid=1);new['items'][0]['text']='平时周六可以预约，本周六闭馆。'
        second=routes.compose(doc(card(1),card(2),card(3),card(4)),
           call(new,path([3],title='区图书馆'),path([4],name='校内自习室',title='南楼')),first)
        self.assertEqual(second['groups'][0]['details']['1']['answer'],'平时周六可以预约，本周六闭馆。')
        self.assertEqual([c['kind'] for c in second['updates']],['updated','item','route'])
        self.assertEqual(first['groups'][0]['details']['1']['answer'],'周六可以预约，需核对开放时间。')
        remainder=routes.compose(doc(card(1),card(3),card(4)),call(),second)
        self.assertEqual(remainder['groups'][0]['details']['1']['answer'],'周六可以预约，需核对开放时间。')
    def test_new_evidence(self):
        first=routes.compose(doc(card(1,'线索')),call(path([1])))
        second=routes.compose(doc(card(1,'线索'),card(2)),call(path([2],gid=1,sid=1)),first)
        self.assertEqual(second['updates'][0]['kind'],'evidence')
    def test_duplication_is_not_a_second_summary(self):
        with self.assertRaises(ValueError):
            routes.compose(doc(card(1),card(2)),call(path([1]),path([2])))

"""Reader relevance, public copy boundaries and source integrity."""
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch,Mock
import tempfile,json,copy
from types import SimpleNamespace

import briefing as b
import daily_focus as f
import model_bridge as model
import frontier

def group(*ids,fit=5,use=4):
    return dict(ids=list(ids),fit=fit,use=use,angle='cost')

def make_rows():
    return [dict(key=str(i),stamp=str(i),origin=str(i),kind='文章',day=b.day(),
        family='same',domain='交通',topic='换乘行程',claim='过河换车',quotes=[
        dict(quote='码头的船到对岸需要半个小时，末班车在船靠岸前就开走了。')]) for i in range(1,6)]

def draft(title='末班车比渡船早到，换乘要核对靠岸时间'):
    return dict(accept=True,title=title,intro='下班坐渡船再换车，得先查船什么时候能靠岸。',
        paragraphs=[dict(text='一位通勤者查了上船时间。渡船到对岸还要走半个小时，没等船靠岸，对面车站的末班车就开走了。',refs=[1]),
        dict(text='把渡船到达的时刻和末班车出发的时刻放在一起，才能看出哪一班船能赶上回家的车。',refs=[1])])

def accept():
    return dict(accept=True,evidence=[dict(paragraph=i,ref=1,quote='到对岸需要半个小时') for i in [1,2]])

class Daily(TestCase):
    def setUp(self):
        self.rows=make_rows()
        self.profile=f.profile('一段不该出现在公开稿件的偏好',[],[])
    def test_prefilter_at_scale_even_when_last_source_matters(self):
        rows=[dict(self.rows[0],key=str(i),topic='戏剧赏析') for i in range(120)]
        rows[-1]['topic']='节省通勤开支'
        with patch('retrieval.vector_scores',return_value={}):
            ranked=f.shortlist(rows,f.profile('节省通勤开支',[],[]),None)
        self.assertEqual(len(ranked),75)
        self.assertEqual(ranked[0]['key'],'119')
    def test_skip_weak_missing_and_invalid_inputs(self):
        for groups in [[],[group(1,fit=3)],[group(1,use=2)],[group(True)],[group(1,2,42)],
                       [group(1,fit=6)],[dict(group(2),angle='隐私')]]:
            with self.assertRaises(f.NothingNew):
                f.select(self.rows,self.profile,[],lambda *a:dict(groups=groups))
        with self.assertRaises(ValueError):f.select(self.rows,f.profile('',[],[]),[],Mock(side_effect=AssertionError))
    def test_dont_join_unrelated_groups_or_force_different_domains(self):
        picked=f.select(self.rows,self.profile,[],lambda *a:dict(groups=[group(1,2),group(3),group(4),group(5)]))
        def plan(*args):
            return dict(topics=[dict(question='一个实际问题',refs=ids) for ids in [[1,3],[1],[2],[3],[4],[5]]])
        topics=b.proposal(picked,plan)
        self.assertEqual([[x['key'] for x in t[2]] for t in topics],[['1'],['3'],['4']])
    def test_relevance_kept_private_and_reader_can_veto(self):
        log=[]
        def reply(role,data):
            log.append(role)
            if role=='interest':
                self.assertIn('interests',data)
                if data['briefFit']=='select':return dict(groups=[group(2)],_team=dict(remember='私有'))
                return dict(keep=keep)
            self.assertNotIn(self.profile['interests'],json.dumps(data,ensure_ascii=False))
            if role=='brief_plan':return dict(topics=[dict(question='具体问题',refs=[1])])
            if role=='brief_finish':return accept()
            return draft()
        keep=[]
        with self.assertRaises(f.NothingNew):b.edition(self.rows,reply,reader=self.profile)
        keep=[1];log.clear()
        issue=b.edition(self.rows,reply,reader=self.profile)
        self.assertEqual(log[0],log[-1])
        self.assertEqual(log.count('interest'),2)
        self.assertLessEqual(issue['requests'],16)
        self.assertNotIn(self.profile['interests'],json.dumps(issue,ensure_ascii=False))
        self.assertEqual(issue['stories'][0]['angle'],'算清成本')
    def test_broken_model_output_cannot_spend_reader_review_slot(self):
        log=[]
        def answer(role,data):
            log.append(role)
            if role=='interest':
                if data['briefFit']=='select':return dict(groups=[group(i) for i in (1,2,3)])
                return dict(keep=[1])
            if role=='brief_plan':
                return dict(topics=[dict(question='乘车问题',refs=[i]) for i in (1,2,3)])
            if role=='brief_write':return {}
            if role=='brief_check' and log.count(role)>1:
                raise ValueError('模型未返回完整的 JSON')
            if role=='brief_finish':return accept()
            return draft()
        issue=b.edition(self.rows,answer,reader=self.profile)
        self.assertEqual(log[-1],'interest')
        self.assertLessEqual(len(log),16)
        self.assertEqual(len(log),issue['requests'])
        self.assertEqual(len(issue['stories']),1)
    def test_context_does_not_corrupt_old_archive(self):
        source=dict(quote='渡船需要半小时',text='我常去的码头，渡船需要半小时。先看抵达时刻。')
        self.assertIn('抵达时刻',b.source_context(source))
        self.assertEqual(b.source_context(dict(source,text='不相关的话')),source['quote'])
        self.assertNotIn('foo@demo.com',b.source_context(dict(source,text='foo@demo.com 说渡船需要半小时')))
        x=dict(self.rows[0],contexts=[dict(quote='交叉核对时间')])
        old=dict(refs={'1':'1'})
        new=dict(old,passages={'1':b.digest(x['contexts'])})
        self.assertTrue(b.current(new,{'1':x}))
        x['contexts'][0]['quote']='已改'
        self.assertFalse(b.current(new,{'1':x}))
        self.assertTrue(b.current(old,{'1':x}))
    def test_tighten_rechecks_full_context_before_publication(self):
        rows=[dict(self.rows[0],cluster=1,angle='做选择')]
        story=dict(b.checked(draft(),rows),question='下班是否赶得上末班车')
        original=copy.deepcopy(story)
        calls=[]
        def call(role,data):
            calls.append(role)
            if role=='brief_check':
                self.assertEqual(data['previous']['title'],story['title'])
                self.assertNotIn('interests',data)
                return draft('赶末班车要先算上渡河时间')
            return accept()
        revised=b.tighten(story,rows,call)
        self.assertEqual(calls,['brief_check','brief_finish'])
        self.assertTrue(revised['audited'])
        self.assertEqual(story,original)
        self.assertIsNone(b.tighten(story,rows,lambda r,d:draft() if r=='brief_check' else {'accept':False}))
        before='对照组下船时车已经开走了。'+'水'*320
        item=dict(text=before+'靠岸需要时间',quote='靠岸需要时间')
        self.assertIn('对照组',b.source_context(item))
    def test_no_unreadable_or_repeated_claims(self):
        s=b.checked(draft(),[dict(self.rows[0],cluster=1)])
        self.assertTrue(f.readable(s))
        s['paragraphs'][1]['text']=s['paragraphs'][0]['text']
        self.assertFalse(f.readable(s))
        self.assertEqual(f.review([s],self.profile,[],Mock(side_effect=AssertionError)),[])
        with self.assertRaises(ValueError):
            f.review([b.checked(draft(),[dict(self.rows[0],cluster=1)])],self.profile,[],lambda *a:dict(keep=[True]))
    def test_daily_and_followup_prompts_are_separate(self):
        self.assertEqual(model.instructions('interest',dict(briefFit='review')),f.REVIEW)
        self.assertEqual(model.instructions('interest',dict(briefFit='select')),f.SELECT)
        self.assertNotIn('groups',model.instructions('interest',{}))
        self.assertIn('追访',model.instructions('brief_plan',dict(followup=True)))
        self.assertNotIn('三四个真正不同',model.instructions('brief_plan',{}))
    def test_desk_blocks_hidden_automatic_repeats_and_stale_editions(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent/'runtime',ignore_cleanup_errors=True) as path:
            e=frontier.Frontier(path)
            try:
                e.set_interest('降低通勤费用')
                desk=b.Desk(SimpleNamespace(engine=e,alive=lambda:True),None)
                settings=dict(autoBrief=True,semantic=True,hiddenBriefIds=['1'])
                desk.update(settings)
                desk.sources=lambda:{x['key']:x for x in self.rows}
                calls=[]
                def api(role,d,*args,**kw):
                    calls.append(d)
                    return dict(value=dict(groups=[]))
                with patch.object(model,'budget',return_value=dict(shared=30)),patch.object(e.team,'call',side_effect=api):
                    desk.run(desk.epoch,'auto','')
                    desk.run(desk.epoch,'auto','')
                    self.assertEqual(len(calls),1)
                    self.assertEqual(len(calls[0]['candidates']),4)
                    self.assertNotIn('1',desk.data.get('profiles',{}))
                    prior=desk.epoch
                    desk.update(dict(settings,preferredDomains=['交通']))
                    desk.run(prior,'brief','all')
                    self.assertEqual(len(calls),1)
                    desk.run(desk.epoch,'auto','')
                    self.assertEqual(len(calls),2)
            finally:e.close()

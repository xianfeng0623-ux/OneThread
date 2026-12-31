"""Regression tests for ranking the subject instead of the surrounding document."""
import unittest
import lead_priority as pr
import lead_value as lv
import discovery
from frontier import Frontier

class DiscoveryTests(unittest.TestCase):
    def score(self,term='余热回收',**fields):
        b=dict(label=term,ref=dict(quote=term+'可以把散失的热量用于预热进水吗？'))
        x=dict(relation='direct',scores=[4,4,5,4,4,1,2],evidence='question',cost=3,
            role='mechanism',gap='mechanism',reason='mechanism',novelty='mechanism',
            changeQuote='散失的热量用于预热进水',probe=4,tier='S',subject='route',test='能否减少外部能源需求？')
        x.update(fields)
        return pr.calibrate(lv.evaluate(x,False),pr.signals(b,x,[]),False)

    def test_route_uncertain_but_worth_testing(self):
        r=self.score()
        self.assertEqual((r['version'],r['tier'],r['confidence']),(4,'S',20))
        self.assertEqual(lv.decide(r,True),'preview')
        self.assertEqual(self.score(changeQuote='无出处的新增说法')['tier'],'X')
        self.assertEqual(self.score(test='')['tier'],'X')

    def test_subject_is_not_the_source(self):
        for name in ('BluePipe','红杉一号','雾化器二代'):
            r=self.score(name,subject='entity')
            self.assertEqual(r['tier'],'C')
            self.assertLessEqual(r['priority'],24)
            self.assertEqual(lv.decide(r,True),'watch')
        self.assertEqual(self.score('这款产品',subject='mention')['tier'],'D')
        self.assertEqual(self.score('了装置')['tier'],'X')

    def test_novel_question_can_be_a_concept(self):
        r=self.score('相变潜热',tier='A',subject='concept',novelty='unknown',
                     gap='meaning',role='unknown',changeQuote='')
        self.assertEqual(r['tier'],'A')
        self.assertEqual(lv.decide(r,True),'preview')
        self.assertEqual(lv.decide(r,False,True,False),'watch')

    def test_conflicting_labels_use_grounded_facts(self):
        r=self.score('隔热原理',tier='B',subject='concept')
        self.assertEqual((r['tier'],r['features']['suggested']),('A','B'))
        r=self.score('绝热极限',tier='A',subject='concept',novelty='condition',gap='conditions')
        self.assertEqual(r['tier'],'B')
        r=self.score('温差发电',tier='B',subject='concept',changeQuote='不存在于原文的句子')
        self.assertEqual(r['tier'],'X')

    def test_real_exception_survives(self):
        r=self.score('特定设备',tier='B',subject='entity',role='example',novelty='counter')
        self.assertEqual(r['tier'],'B')
        r=self.score('另一设备',tier='B',subject='entity',role='example',novelty='counter',changeQuote='')
        self.assertEqual(r['tier'],'C')

    def test_scheduler_prefers_tier_and_honors_pins(self):
        e=object.__new__(Frontier)
        def candidate(i,tier,score):
            return dict(id=str(i),ref=dict(source='x'),label=str(i),priority=1,created=i,
                relation='direct',status='ready',stage='search',rnd=0,rating=dict(tier=tier,priority=score))
        a,b,c,d=[candidate(i,t,x) for i,(t,x) in enumerate(zip('SABC',[50,90,98,100]))]
        j=dict(id='study',front=[d,c,b,a],auto=False,batch=0)
        e.jobs={'study':j};e.live={};e.interest=True
        a['stage']='preview'
        self.assertIs(e.choose(j),a)
        a['status']='running';b['stage']='preview'
        self.assertIs(e.choose(j),c)
        d['manual']=True
        self.assertIs(e.choose(j),d)
        self.assertTrue(discovery.allowed(d))
        d.pop('manual')
        self.assertFalse(discovery.allowed(d))


    def test_reviewer_gets_only_conflicts_and_no_previous_answers(self):
        from interest import Interest
        from unittest.mock import Mock
        import copy
        row=dict(id=2,tier='C',subject='entity',gap='meaning',role='example',test='含义待查',
                 scores=[2,3,1,2,3,1,1],probe=3,cost=1,reason='weak',relation='adjacent',
                 evidence='question',novelty='instance',basis=[])
        original=dict(value=dict(items=[dict(id=1,relation='direct'),row]))
        data=dict(candidates=[dict(id=1,statement='局部过滤能节水'),dict(id=2,term='膜分离')])
        reviewed=dict(row,id=1,tier='A',subject='concept',role='mechanism',novelty='mechanism')
        e=Interest()
        e.team=Mock()
        e.team.call.side_effect=[copy.deepcopy(original),dict(value=dict(items=[reviewed]))]
        j=dict(cfg=dict(limit=120))
        out=e.assess_candidates(j,data,lambda:True)
        self.assertEqual(e.team.call.call_args.args[1],dict(candidates=[dict(id=1,term='膜分离')],semanticReview=True))
        self.assertEqual(out['value']['items'][1]['tier'],'A')
        self.assertTrue(out['value']['items'][1]['_secondRead'])
        self.assertEqual(out['value']['items'][1]['id'],2)
        self.assertEqual(out['value']['items'][1]['_firstTier'],'C')
        e.team.call.side_effect=[copy.deepcopy(original),dict(error='额度不足')]
        self.assertEqual(e.assess_candidates(j,data,lambda:True),original)
        self.assertFalse(discovery.needs_review(dict(row,probe=1,gap='clear')))
        self.assertFalse(discovery.can_start(dict(ref={'source':'x'},rnd=4,rating=dict(tier='C'))))


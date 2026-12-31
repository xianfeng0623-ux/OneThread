"""Offline regression tests for independent scores and publication decisions."""
import datetime as dt
from unittest import TestCase
import lead_assessment as assessment
import lead_priority as ranking
import lead_value as value
import investigation_edit as editing
from test_lead_value import item


class ThreeMetrics(TestCase):
    def rated(self,trust=1,evidence='question',**kwargs):
        b=dict(label='节水装置',ref=dict(quote='节水装置采用分段回收，循环利用？'))
        x=dict(item('direct',[4,4,5,4,3,trust,2],'mechanism'),role='mechanism',
               evidence=evidence,probe=5,novelty='mechanism',methodId='',
               changeQuote='采用分段回收，循环利用')
        x.update(kwargs)
        facts=ranking.signals(b,x,[],[dict(id='m1',name='储水器')])
        return ranking.calibrate(value.evaluate(x,False),facts,True)
    def test_value_independent_of_trust(self):
        low=self.rated()
        high=self.rated(5,'primary')
        self.assertEqual(low['version'],3)
        self.assertEqual(low['points'],high['points'])
        self.assertGreater(low['points'],75)
        self.assertEqual(low['confidence'],20)
        self.assertEqual(high['confidence'],60)
        self.assertEqual(value.decide(low,True),'preview')
        self.assertEqual(value.decide(low,False,True,True),'watch')
    def test_no_name_bonus(self):
        r=self.rated(5,'primary',role='example',novelty='instance',methodId='m1')
        self.assertLessEqual(r['priority'],24)
        self.assertEqual(value.decide(r,True),'watch')
        self.assertGreater(r['confidence'],r['points'])
    def test_price_and_urgency_change_order_only(self):
        fast=self.rated(cost=1)
        slow=self.rated(cost=5)
        self.assertEqual(fast['points'],slow['points'])
        self.assertEqual(fast['confidence'],slow['confidence'])
        self.assertGreater(fast['priority'],slow['priority'])
        urgent=self.rated(scores=[4,4,5,4,3,1,5])
        self.assertEqual(urgent['points'],slow['points'])
        self.assertGreater(urgent['priority'],slow['priority'])
    def test_cap_and_unsubstantiated_novelty(self):
        r=self.rated(5,'question',changeQuote='材料中不存在的连续文字')
        self.assertEqual((r['bonus'],r['confidence']),(0,20))
        self.assertEqual(self.rated(5,'claim')['confidence'],40)
    def test_scope_recompute(self):
        r=self.rated(scores=[5,1,5,5,4,1,2])
        old=r['points']
        r['world']=True
        ranking.calibrate(r,r['features'],False)
        self.assertGreater(r['points'],old)
        self.assertEqual(r['confidence'],20)


class Publication(TestCase):
    def check(self,txt,second='按照本次记录，还需要核对另一家机构的情况。',rows=()):
        return editing.problems(dict(title='办证初审',text='不同的办理要求',paragraphs=[dict(text=txt),dict(text=second)],refs={'x':1}),rows,dt.date(2027,1,2))
    def test_expired_plans_not_facts(self):
        self.assertTrue(self.check('车站将于2026年12月31日迁址。'))
        self.assertFalse(self.check('原材料称车站计划迁址，目前进度未核实。'))
        self.assertFalse(self.check('车站将于2027年3月1日迁址。'))
    def test_internal_markers(self):
        for bad in ['id4 是同一平台','article:334455','独立为 false']:
            self.assertTrue(self.check(bad))
    def test_repetition(self):
        self.assertTrue(self.check('处理同一笔申请需要两天。','处理同一笔申请需要两天！'))

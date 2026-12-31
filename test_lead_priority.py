"""Offline fixtures exercise review, assignment and replay, independent of a specific user query."""
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

from frontier import Frontier,edge
from test_lead_value import item,row,result
import lead_priority as ranking
import lead_value as value
import model_bridge as model


class Priority(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(dir=Path(__file__).parent/'runtime',ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        ledger=patch.object(model,'LEDGER',Path(tmp.name)/'usage.sqlite')
        ledger.start();self.addCleanup(ledger.stop)
        self.e=e=Frontier(tmp.name);self.addCleanup(e.close)
        e.team.policy['enabled']=False  # regression contract for the non-agent fallback
        e.set_interest('科学与文化')
        self.j=j=e.launch('studyA','如何看展',dict(ai=True,sites=['bilibili']),False)
        e.rescreen(j)
        self.root=j['front'][0]
        self.root.update(stage='complete',status='complete')
        j['outline']=dict(groups=[dict(name='预约入场',scope='参观前在官网登记',
                                       sections={'1':'甲馆网上登记'})])
    def add(self,name,text,key=1):
        doc=dict(row(name,key),body=name+text)
        return self.e.add(self.j,name,name,self.root['id'],'活动公告',edge(doc,name))
    def rate(self,b,**changes):
        x=dict(item('direct',[5]*7,'clear'),role='example',probe=5,methodId='m1',novelty='instance')
        x.update(changes)
        with patch.object(model,'run',return_value=result(x)):
            self.e.inspect(self.j,[b],self.e.signature,self.e.interest)
        return b['rating']
    def test_new_provider_same_method_not_spent(self):
        b=self.add('乙馆','现在也可以在官网登记预约入场')
        r=self.rate(b)
        self.assertEqual((r['points'],r['opportunity'],r['methodName']),(24,24,'预约入场'))
        self.assertEqual((b['decision'],b['status']),('watch','archive'))
        self.assertIsNone(self.e.choose(self.j))
        self.add('乙馆','开始用志愿服务换门票',2)
        self.assertEqual(b['status'],'review')
        r=self.rate(b,role='path',methodId='',novelty='mechanism',changeQuote='用志愿服务换门票')
        self.assertEqual((b['status'],b['decision']),('ready','deepen'))
        self.assertIs(self.e.choose(self.j),b)
    def test_unsupported_novelty_not_promoted(self):
        b=self.add('夏季馆','公布下一期开放时间')
        r=self.rate(b,role='condition',novelty='condition',changeQuote='首次允许现场免预约')
        self.assertEqual((r['delta'],r['bonus'],b['decision']),('',0,'preview'))
        self.assertLessEqual(r['points'],48)
        self.assertLessEqual(r['opportunity'],48)
    def test_difference_prioritizes_without_inflating_evidence(self):
        b=self.add('夏季馆','取消提前登记，所有人只需现场出示学生证')
        r=self.rate(b,role='condition',novelty='counter',scores=[4]*7,changeQuote='取消提前登记')
        self.assertEqual((r['points'],r['priority'],r['bonus']),(80,86,8))
        self.assertEqual(self.e.rating_input(self.j,[b],'')['knownMethods'][0]['examples'],['甲馆网上登记'])
    def test_unfamiliar_terms_with_context_and_enumeration(self):
        b=self.add('热回收','究竟怎么运行？')
        r=value.evaluate(item('unclear',[1,1,1,2,1,1,2]),True)
        facts=ranking.signals(b,{},[dict(excerpt='原文片段')]*3)
        ranking.calibrate(r,facts,True)
        self.assertGreater(r['opportunity'],r['points'])
        b=self.add('蓝盒子','、黄盒子、绿盒子')
        r=self.rate(b,role='mention',novelty='unknown',methodId='')
        self.assertLessEqual(r['opportunity'],38)
    def test_legacy_queue_once_on_resume_and_manual_exclusion(self):
        old=self.add('冰场','可以登记')
        pinned=self.add('冰厅','也可登记')
        for b in [old,pinned]:
            b.update(status='ready',stage='preview',rating=value.evaluate(item(),False))
        pinned['manual']=True
        self.j['status']='paused'
        self.e.compare_queue(self.j)
        self.assertEqual(old['status'],'ready')
        self.j['status']='running'
        self.e.compare_queue(self.j)
        self.assertEqual((old['status'],pinned['status']),('review','ready'))
        self.rate(old,role='unknown',methodId='',novelty='unknown',gap='meaning')
        self.e.compare_queue(self.j)
        self.assertEqual(old['status'],'ready')
        self.assertIs(self.e.choose(self.j),pinned)
    def test_preview_reclassifies_a_different_topic_as_an_instance(self):
        self.j['topic']='解决厂房散热'
        self.j['outline']['groups']=[dict(name='强制通风',scope='使用风机增加空气交换')]
        b=self.add('风塔','是怎样降温的？')
        self.rate(b,role='unknown',methodId='',novelty='unknown',gap='meaning')
        self.assertEqual(b['stage'],'preview')
        b.update(status='running')
        x=dict(item('direct',[5]*7,'clear',basis=[1]),role='example',methodId='m1',novelty='instance')
        ref=dict(quote='风塔通过电动风机增加空气交换',source='bilibili',kind='comment',title='用途')
        with patch.object(self.e,'preview_material',return_value=dict(local=1,log=[],rows=[ref])),patch.object(model,'run',return_value=result(x)):
            self.e.advance(self.j,b)
        self.assertEqual((b['decision'],b['rating']['methodName']),('watch','强制通风'))
    def test_global_and_unclassified_results(self):
        auto=dict(auto=True,findings=[],cfg=self.j['cfg'])
        self.assertEqual(ranking.catalog(auto,[self.j])[0]['name'],'预约入场')
        auto['auto']=False
        self.assertFalse(ranking.catalog(auto,[self.j]))
        b=self.add('春展','在官网预约')
        r=self.rate(b,role='unknown',novelty=None,methodId=None)
        self.assertEqual((r['points'],b['decision']),(48,'preview'))
    def test_invalid_method_and_untrusted_quote(self):
        b=self.add('乙馆','提前登记预约入场')
        data=ranking.catalog(self.j)
        cmp=ranking.comparison(b,dict(methodId='m404',novelty='instance'),[],data)
        self.assertEqual(cmp['novelty'],'unknown')
        cmp=ranking.comparison(b,dict(methodId='m1',novelty='mechanism',changeQuote=['bad']),[],data)
        self.assertEqual(cmp['delta'],'')
        self.j.pop('outline')
        self.j['findings']=[dict(name='不公开',statement='内部材料',support=[dict(source='qq')],relevance='direct')]
        self.assertEqual(ranking.catalog(self.j),[])

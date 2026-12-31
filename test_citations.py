import unittest
import citations,briefing
from copy import deepcopy

class MultiSource(unittest.TestCase):
    def setUp(self):
        self.rows=[dict(key='k',quotes=[dict(quote='只接受学生预约参加'),dict(quote='还有人说周五全天闭馆')])]
        self.story=dict(title='周五闭馆吗',text='先核对开馆日期',refs={'k':'1'},paragraphs=[dict(text='周五的安排如何核实',refs=['k'])])
        self.verdict=dict(accept=True,evidence=[dict(paragraph=1,ref=1,quote='只接受学生预约'),dict(paragraph=1,ref=1,quote='周五全天闭馆')])
    def test_separate_excerpts_from_one_record(self):
        result=briefing.fact_pass(self.story,self.verdict,self.rows)
        self.assertEqual([0,1],[item['index'] for item in result['citations'][0]['k']])
        self.assertEqual(result['paragraphs'][0]['anchors']['k'],'只接受学生预约')
    def test_never_join_distinct_excerpts(self):
        for phrase in ('只接受学生预约参加还有人说','只接受学生预约','[已隐藏]','[链接]显示周五'):
            verdict=deepcopy(self.verdict);verdict['evidence'][1]['quote']=phrase
            self.assertIsNone(citations.match(self.story,verdict,self.rows))
    def test_no_invented_source(self):
        self.rows[0]['quotes'][0]['quote']+='周五全天闭馆'
        self.assertIsNone(citations.match(self.story,self.verdict,self.rows)[0]['k'][1]['index'])
    def test_story_and_paragraph_bound(self):
        for value in (0,True,2,'1'):
            v=deepcopy(self.verdict);v['evidence'][0]['ref']=value
            self.assertIsNone(citations.match(self.story,v,self.rows))
        self.story['paragraphs'].append(dict(text='周五的安排如何核实',refs=['k']))
        self.assertIsNone(citations.match(self.story,self.verdict,self.rows))


    def test_numbers_cannot_hide_in_unused_context(self):
        self.rows[0]['quotes'][0]['quote']+='，只开放30个名额'
        self.story['paragraphs'][0]['text']='据称只开放30个名额'
        self.assertIsNone(briefing.fact_pass(self.story,self.verdict,self.rows))
        self.verdict['evidence'][0]['quote']='只开放30个名额'
        self.assertTrue(briefing.fact_pass(self.story,self.verdict,self.rows))
        self.story['title']='60人能约吗？'
        self.assertIsNone(briefing.fact_pass(self.story,self.verdict,self.rows))

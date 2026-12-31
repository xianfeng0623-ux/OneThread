import unittest
import research_director as d
from interest import Interest
import discovery
class TestDirector(unittest.TestCase):
 def test_plan_beats_score(self):
    rows=[dict(id=str(i),label=str(i),parent='',scope='map',priority=i,q='sample',status='ready',created=i,stage='search',rnd=0,ref=dict(source='forum'),rating=dict(tier='D' if i==0 else 'S',priority=i*30)) for i in range(5)]
    rows[0]['status']='archive';rows[4]['manual']=True
    rows[3]['scope']='world'
    j=dict(front=rows,topic='调查',cfg=dict(sites=['forum']),findings=[])
    out=dict(defer=[dict(ids=[3],why='不影响答案')],plan=[dict(pick=2,direction='路径二',why='例外',intent='check'),dict(pick=0,direction='路径一',mode='probe',why='空白',related=[1,4],intent='frontier',opens='新的待查领域')])
    self.assertTrue(d.apply(j,out,d.packet(j,True)))
    self.assertGreater(Interest().rank(j,rows[0]),Interest().rank(j,rows[2]))
    self.assertTrue(discovery.allowed(rows[0]))
    self.assertEqual(rows[1]['status'],'archive')
    self.assertEqual(rows[3]['status'],'archive')
    self.assertEqual(rows[4]['status'],'ready')
    self.assertFalse(d.apply(j,dict(plan=[dict(pick=999,direction='不可用',why='x')]),d.packet(j,True)))

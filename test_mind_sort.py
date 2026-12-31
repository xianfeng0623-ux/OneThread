import json
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock
import mind_sort as ms
from interest import Interest

class MindSortTests(unittest.TestCase):
    def test_parallel_roles_keep_ids_and_only_cite_own_records(self):
        doc=ms.personal_material(dict(question='如何选择记录工具？',cards=[
            dict(key='privateId'+str(i),name='摘录'+str(i),record=i%2==0) for i in range(34)]))
        original=json.dumps(doc)
        barrier=threading.Barrier(2)
        calls=[]
        def ask(role,data):
            calls.append(role)
            self.assertNotIn('privateId',json.dumps(data))
            if role=='design':return {'groups':[dict(name='纸质'),dict(name='电子')]}
            if role=='sort':
                barrier.wait(timeout=4)
                return {'placements':[[c['id'],1,0,'route'] for c in data['cards']]}
            if role=='audit':return {'changes':[[2,2,0]]}
            if role=='align':
                self.assertEqual(data['groups'][1]['name'],'纸质')
                self.assertEqual(data['current'][1][-3:],[2,0,'lead'])
                return {'changes':[[34,0,0,'lead'],[3,2,0,'route']]}
            if role=='explain':
                return {'answers':[dict(group=1,text='跨分组引用',refs=[1,2,3,999]),dict(group=1,text='仅供参考',refs=[1])]}
            self.fail(role)
        plan=ms.classify(doc,ask)
        self.assertEqual(original,json.dumps(doc))
        self.assertEqual(plan['groups'][0]['refs'],['privateId0'])
        self.assertEqual(plan['groups'][0]['answer'],'仅供参考')
        self.assertEqual(plan['paths']['privateId33'],[0,0])
        self.assertEqual(plan['pending'],17)
        self.assertEqual(plan['types']['privateId1'],'lead')
        self.assertEqual(len(plan['paths']),34)
        self.assertEqual(len(calls),ms.cost(34))
        self.assertEqual(calls,['design','sort','sort','audit','align','explain'])

    def test_route_contract_and_section_sources(self):
        doc=ms.personal_material(dict(question='怎样去外地？',cards=[
            dict(key='a',name='高铁',record=True),dict(key='b',name='轮渡',record=True),
            dict(key='c',name='售票处'),dict(key='d',name='地图',record=True),
            dict(key='e',name='候补',record=True),dict(key='f',name='拼车')]))
        def ask(role,d):
            self.assertEqual(d['editorPreference'],'按交通方式')
            if role=='design':
                return dict(axis='交通方式',groups=[dict(name='公共交通',scope='按线路购票',sections=['铁路','水路']),dict(name='共享出行')])
            self.assertEqual(d['axis'],'交通方式')
            self.assertEqual(d['groups'][1]['scope'],'按线路购票')
            if role=='sort':return dict(placements=[[1,1,1,'route'],[2,1,2,'route'],[3,1,1,'route'],[4,1,1,'context'],[5,1,1,'method'],[6,2,0,'route']])
            if role in ('audit','align'):
                self.assertEqual(next(r[1] for r in d['current'] if r[0]==3),'线索')
                return dict(changes=[[2,800,0,'route']],outline=[dict(name='编造的目录')])
            self.assertEqual(role,'explain')
            self.assertEqual({row[0] for row in d['groups'][1]['records']},{1,2,5})
            return dict(answers=[dict(group=1,section=1,refs=[1,2],text='跨组混用'),dict(group=1,section=2,refs=[2],text='水路待复核')])
        p=ms.classify(doc,ask,preference='按交通方式')
        self.assertEqual(p['groups'][0]['details'],{2:dict(answer='水路待复核',refs=['b'])})
        self.assertTrue(p['groups'][1]['candidate'])
        self.assertEqual(p['paths']['d'],[0,0])
        self.assertEqual((p['pending'],p['context']),(2,1))
        self.assertEqual(p['types']['e'],'method')
        self.assertEqual(p['groups'][0]['name'],'公共交通')
    def test_sources_and_scope(self):
        route=dict(id='a',scope='map',status='complete',rnd=1,parent='root',label='线索',ref=dict(source='zhihu',quote='公开'))
        f=dict(route='a',id='ok',relevance='direct',support=[dict(source='tieba')],name='依据',statement='说明',state='待核实')
        j=dict(topic='问题',front=[route,dict(route,id='b',ref=dict(source='qq',quote='私有')),
            dict(route,id='c',scope='world'),dict(route,id='d',status='review')],
            findings=[f,dict(f,id='adj',relevance='adjacent'),dict(f,id='hidden',route='b'),
            dict(f,id='mixed',support=f['support']+[dict(source='qq')]),dict(f,id='no',support=[{}])])
        self.assertEqual([c['key'] for c in ms.material(j)['cards']],['a','ok'])

    def test_invalid_or_ambiguous_ids(self):
        self.assertEqual(ms.validate([[1,1,1],[1,1,1],[2,8,2],[3,1,9]],{1,2,3},{1:{'sections':{}}}),{3:(1,0)})
        with self.assertRaises(ValueError):
            ms.personal_material({'cards':[dict(key='a'),dict(key='a')]})
        with self.assertRaises(ValueError):
            ms.classify(ms.personal_material({'cards':[dict(key='a')]}),lambda *args:{'groups':[{'name':'组'}]})

    def test_profile_does_not_discard_paused_material(self):
        obj=SimpleNamespace(lock=threading.RLock(),jobs={'a':dict(status='paused'),'b':dict(status='running')},rescreen=Mock(),wake=threading.Event())
        Interest.set_interest(obj,'新方向')
        obj.rescreen.assert_called_once_with(obj.jobs['b'])

    def test_only_two_preceding_versions(self):
        editor=ms.MindEditor(SimpleNamespace(engine=SimpleNamespace(save=Mock())))
        j={}
        for i in range(4):editor.save(j,{'version':str(i)})
        self.assertEqual([v['version'] for v in j['priorOutlines']],['2','1'])
        editor.close()


"""Offline regressions for incremental classification, evidence and authoring."""
import unittest, copy, threading
from unittest.mock import Mock,patch
from types import SimpleNamespace
import route_editor as ed, mind_sort as ms, briefing

def card(i,kind='记录'):
    return dict(id=i,key='c'+str(i),name='地方'+str(i),status='待核实',text='留言称图书馆能预约',kind=kind)
def doc(*items):
    return dict(question='哪里可以自习？',cards=list(items))
def path(ids,name='公共图书馆',title='市图书馆',gid=0,sid=0):
    return dict(id=gid,name=name,distinct='提供自习座位',summary='可预约',fit='conditional',
                items=[dict(id=sid,name=title,ids=ids,text='周六可以预约，需核对开放时间。')])
def call(*routes,**extra):
    return Mock(return_value=dict(routes=list(routes),**extra))

class Routes(unittest.TestCase):
    def test_new_branch_and_existing_items(self):
        first=ed.compose(doc(card(1)),call(path([1])))
        before=copy.deepcopy(first)
        update=call(path([2],'换了名字','改名',1,1),path([3],'公共图书馆','区图书馆'),path([4],'校内自习室','南楼'))
        second=ed.compose(doc(card(1),card(2),card(3),card(4)),update,first)
        data=update.call_args[0][1]
        self.assertEqual([2,3,4],[c['id'] for c in data['cards']])
        self.assertEqual(['公共图书馆'],[c['name'] for c in data['catalog']])
        self.assertEqual({'c1':[1,1],'c2':[1,1],'c3':[1,2],'c4':[2,1]},second['paths'])
        self.assertEqual(second['groups'][0]['sections']['1'],'市图书馆')
        self.assertEqual(before,first)
        unchanged=Mock(side_effect=AssertionError)
        copy2=ed.compose(doc(card(1),card(2),card(3),card(4)),unchanged,second)
        self.assertEqual(copy2['version'],second['version'])
        self.assertEqual(copy2['batches'],0)
    def test_evidence_and_multiple_uses(self):
        lead=card(1,'线索')
        result=ed.compose(doc(lead,card(2),card(3)),call(path([1]),path([1,2],'自习室','西区'),context=[3]))
        self.assertTrue(result['groups'][0]['candidate'])
        self.assertEqual(result['groups'][1]['details']['1']['refs'],['c2'])
        self.assertEqual(result['paths']['c1'],[1,1])
        self.assertEqual(result['paths']['c3'],[0,0])
        updated=ed.compose(doc(card(1),card(3)),call(path([1],gid=1,sid=1)),result)
        self.assertEqual(len(updated['groups']),1)
        self.assertFalse(updated['groups'][0]['candidate'])
        self.assertEqual(updated['added'],1)
    def test_invalid_updates_safe(self):
        first=ed.compose(doc(card(1)),call(path([1])))
        for wrong in (path([3]),path([2],gid=3),{**path([2],'另一个'),'distinct':''}):
            with self.assertRaises(ValueError):ed.compose(doc(card(1),card(2)),call(wrong),first)
        self.assertEqual(len(first['paths']),1)
        other=dict(doc(card(1)),question='去哪里吃饭？')
        self.assertEqual(ed.cost(other,first),1)
    def test_publication_and_review(self):
        rows=doc(*[card(i) for i in range(1,25)])
        initial=dict(routes=[path([1]),path([2],'另一类')],context=list(range(3,25)))
        reply=dict(routes=[dict(name='图书馆',items=[dict(item=i,name='场所'+str(i),text='待核实') for i in [1,2]])])
        plan=ed.compose(rows,Mock(side_effect=[initial,reply]))
        self.assertEqual(plan['batches'],2)
        self.assertEqual(len(plan['groups']),1)
        self.assertEqual(len(plan['paths']),24)
        reply['routes'][0]['items'].pop()
        with self.assertRaises(ValueError):ed.compose(rows,Mock(side_effect=[initial,reply]))
    def test_late_arrivals_are_incremental(self):
        job=dict(id='j',status='running',auto=False,cfg={'limit':100})
        eng=SimpleNamespace(lock=threading.RLock(),jobs={'j':job},prefs={},save=Mock())
        app=SimpleNamespace(engine=eng,paused=False,closing=False,alive=lambda:True)
        editor=ms.MindEditor(app)
        try:
            editor.update(dict(autoMind=True,semantic=True))
            current=doc(card(1))
            with patch.object(ms,'material',return_value=doc(card(1),card(2))):
                editor.generate=Mock(return_value=ed.compose(current,call(path([1]))))
                editor.run(job,current,100,True,'')
                self.assertEqual(job['outline']['count'],1)
                editor._request=Mock()
                editor.check();editor._request.assert_not_called()
                editor.waiting['j']-=46;editor.check();editor._request.assert_called_once()
                job['status']='paused';editor.check();editor._request.assert_called_once()
        finally:editor.close()
    def test_no_invented_numbers(self):
        sources=[dict(quotes=[dict(quote='每月 3,000 个名额，比例为 20%')])]
        self.assertTrue(briefing.supported_numbers('3000 个，20％',sources))
        self.assertFalse(briefing.supported_numbers('3000 个，25％',sources))
        self.assertFalse(briefing.supported_numbers('3000％',sources))

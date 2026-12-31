"""Offline regression suite for map updates and resident life cycle."""
import tempfile,unittest,json,time,threading
from pathlib import Path
from unittest.mock import patch
from taxonomy import Atlas,checked_paths
import model_bridge
from research_api import Research
from frontier import Frontier

class AtlasTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(dir=Path(__file__).parent/'runtime',ignore_cleanup_errors=True)
        self.addCleanup(self.temp.cleanup)
        ledger=patch.object(model_bridge,'LEDGER',Path(self.temp.name)/'usage.sqlite')
        ledger.start();self.addCleanup(ledger.stop)
        self.e=Frontier(self.temp.name)
        self.addCleanup(self.e.close)
        self.docs=[dict(notes=[dict(name='固态传感器',domain='物理学',claim='传感器将光信号转换为电信号供程序记录。'),
                               dict(name='时序数据处理',domain='计算机科学',claim='连续采样值由程序记录并分类。')])]
        self.a=Atlas(self.e,lambda:self.docs)
        self.a.config(True,True,500)
        self.calls=[]
        p=patch.object(model_bridge,'run',side_effect=self.fake)
        p.start();self.addCleanup(p.stop)
    def fake(self,kind,data,limit):
        self.calls.append(kind)
        if kind=='atlas':
            return dict(value=dict(groups=[dict(path=['物理学','光电技术'],ids=[1]),dict(path=['计算机科学','数据处理'],ids=[2])]))
        if kind=='atlas_cross':
            return dict(value=dict(links=[dict(id=1,path=['计算机科学','数据采集'],why='记录传感器信号',quote='电信号供程序记录')]))
        if kind=='atlas_check':return dict(value=dict(accept=[1]))
        raise AssertionError(kind)
    def test_single_evidence_multiple_paths(self):
        self.a.step()
        one=self.a.state()
        self.assertEqual((one['count'],one['multi']),(2,1))
        self.assertIn('计算机科学',one['reasons']['固态传感器'])
        self.a.step()
        self.assertEqual(self.calls,['atlas','atlas_cross','atlas_check'])
        self.assertNotIn('items',self.a.state(one['id']))
        self.assertEqual(Atlas(self.e,lambda:[]).state()['items'],one['items'])
    def test_global_undo_and_concurrent_guard(self):
        self.a.step()
        old=self.a.state()
        self.a.restore('',old['id'])
        self.assertFalse(self.a.state()['items'])
        self.a.step()
        self.assertFalse(self.a.state()['items'])
        with self.assertRaises(ValueError):self.a.restore(old['id'],old['id'])
        self.a.restore(old['id'],self.a.state()['id'])
        self.assertEqual(self.a.state()['items'],old['items'])
        self.assertLessEqual(len(self.a.state()['history']),2)
    def test_same_tick_undo_rejects_stale_version(self):
        with patch('taxonomy.time.time_ns',return_value=1900000000000000000):
            self.a.step()
            first=self.a.state()
            self.a.restore('',first['id'])
            second=self.a.state()
            self.assertNotEqual(first['id'],second['id'])
            with self.assertRaises(ValueError):self.a.restore(first['id'],first['id'])
            self.a.restore(first['id'],second['id'])
            third=self.a.state()
            self.assertEqual(len({first['id'],second['id'],third['id']}),3)
            self.assertEqual(first['items'],third['items'])
    def test_missing_quote_no_new_path(self):
        def bad(k,d,l):
            out=self.fake(k,d,l)
            if k=='atlas_cross':out['value']['links'][0]['quote']='材料没有的原句'
            return out
        with patch.object(model_bridge,'run',side_effect=bad):self.a.step()
        self.assertFalse(self.a.state()['multi'])
    def test_invalid_ids_and_path(self):
        bad={'groups':[dict(path=['领域','领域'],ids=[1]),dict(path=['正常','层次'],ids=[True,'1',0,2]),
                       dict(path=['错误','https://example.invalid'],ids=[1])]}
        self.assertFalse(checked_paths(bad,['概念']))
    def test_revoke_during_update(self):
        def revoke(k,d,l):
            self.a.config(False,False,500)
            return self.fake(k,d,l)
        with patch.object(model_bridge,'run',side_effect=revoke):self.a.step()
        self.assertFalse(self.a.state()['items'])
        self.assertFalse(self.a.running)
    def test_quota_retries_without_replacing_map(self):
        self.a.step();old=self.a.state();self.a.request()
        with patch.object(model_bridge,'run',return_value=dict(error='额度已用完')):self.a.step()
        self.assertGreater(self.a.retry,time.time())
        self.assertEqual(old['id'],self.a.state()['id'])
    def test_split_and_merge(self):
        self.docs[0]['notes']=[dict(name=f'样本记录{i}',domain='工程',claim='材料拉力试验的对照数据') for i in range(14)]
        def split(k,d,l):
            if k=='atlas':return dict(value=dict(groups=[dict(path=['工程制造','材料'],ids=list(range(1,15)))]))
            return dict(value=dict(groups=[dict(name='制备',ids=list(range(1,8))),dict(name='测试',ids=list(range(8,15)))]))
        with patch.object(model_bridge,'run',side_effect=split):self.a.step()
        self.assertEqual(set(p[0][-1] for p in self.a.state()['items'].values()),{'制备','测试'})
        self.a.request()
        with patch.object(model_bridge,'run',side_effect=lambda k,d,l:split(k,d,l) if k=='atlas' else dict(value=dict(groups=[]))):
            self.a.step()
        # Consolidating two old branches requires explicit acceptance.
        state=self.a.state()
        self.assertTrue(state['proposal'])
        self.assertEqual(state['countChanges'],14)
        self.assertTrue(all(len(p[0])==3 for p in state['items'].values()))
        self.a.resolve(dict(knownAtlas=state['id'],proposal=state['proposal'],accept=True))
        self.assertTrue(all(p[0]==['工程制造','材料'] for p in self.a.state()['items'].values()))
        self.assertEqual(len(self.a.state()['history']),2)

    def prepare_move(self):
        self.a.step()
        old=self.a.state()
        self.a.request()
        def other(kind,data,limit):
            if kind=='atlas':
                return dict(value=dict(groups=[dict(path=['工程制造','光学仪器'],ids=[1,2])]))
            return dict(value={})
        with patch.object(model_bridge,'run',side_effect=other):self.a.step()
        state=self.a.state()
        self.assertEqual(state['items'],old['items'])
        self.assertEqual(state['id'],old['id'])
        self.assertTrue(state['proposal'])
        return dict(proposal=state['proposal'],knownAtlas=old['id'])

    def test_proposal_survives_restart_and_rejection(self):
        d=self.prepare_move()
        reopened=Atlas(self.e,lambda:self.docs)
        self.assertEqual(len(reopened.preview(d)['changes']),2)
        reopened.resolve(dict(d,accept=False))
        self.assertEqual(reopened.state()['id'],d['knownAtlas'])
        self.assertFalse(reopened.pending())
        reopened.config(True,True,500)
        calls=len(self.calls)
        reopened.step()
        self.assertEqual(len(self.calls),calls)
        with self.assertRaises(ValueError):reopened.resolve(dict(d,accept=True))

    def test_changed_evidence_cannot_accept_old_proposal(self):
        d=self.prepare_move()
        self.docs[0]['notes'][0]['claim']='已有新的说明'
        with self.assertRaises(ValueError):self.a.resolve(dict(d,accept=True))
        self.a.resolve(dict(d,accept=False))
        self.assertEqual(self.a.state()['id'],d['knownAtlas'])

    def test_manual_position_not_rewritten_and_restored(self):
        self.a.step()
        old=self.a.state()
        name='固态传感器'
        d=dict(name=name,knownAtlas=old['id'],path=['工程制造','测量设备'])
        info=self.a.suggest(d)
        d['stamp']=info['stamp']
        with self.assertRaises(ValueError):self.a.correct(dict(d,also=['时序数据处理']))
        self.a.correct(d)
        changed=self.a.state()
        self.assertEqual(changed['pins'],[name])
        self.assertEqual(changed['items'][name][0],d['path'])
        self.assertEqual(changed['items'][name][1],old['items'][name][1])
        with self.assertRaises(ValueError):self.a.correct(d)
        self.a.request()
        with patch.object(model_bridge,'run',side_effect=lambda k,v,l:dict(value=dict(groups=[dict(path=['计算机科学','数据处理'],ids=[1])]))):
            self.a.step()
        self.assertEqual(self.a.state()['items'][name][0],d['path'])
        self.assertFalse(self.a.pending())
        self.a.restore(old['id'],self.a.state()['id'])
        self.assertEqual(self.a.state()['pins'],[])
        self.assertEqual(self.a.state()['items'],old['items'])

    def test_peers_selected_only_and_no_moving_facts(self):
        self.docs[0]['notes']=[dict(name=n,domain='林业',topic='植被',claim='记录') for n in ['松树','杉树','柏树']]
        before=json.dumps(self.docs)
        d=dict(name='松树',knownAtlas='',path=['自然','树木'])
        info=self.a.suggest(d)
        self.assertEqual(len(info['group']),2)
        self.a.correct(dict(d,stamp=info['stamp'],also=['杉树']))
        self.assertEqual(set(self.a.state()['items']),{'松树','杉树'})
        self.assertEqual(before,json.dumps(self.docs))
        d.update(knownAtlas=self.a.state()['id'],release=True)
        self.a.correct(dict(d,stamp=self.a.suggest(d)['stamp']))
        self.assertEqual(self.a.state()['pins'],['杉树'])

class ResidentTests(unittest.TestCase):
    def test_close_window_keep_reading_pause_reopen(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent/'runtime',ignore_cleanup_errors=True) as tmp,patch.object(model_bridge,'LEDGER',Path(tmp)/'usage.sqlite'):
            r=Research(tmp,video_source=lambda:[])
            self.assertFalse(r.alive())
            ready=threading.Event();resume=threading.Event();done=threading.Event()
            def read(*args):
                ready.set();resume.wait(5)
                return dict(rows=[],log=[dict(site='github',q='资料',read='说明',n=0,error='')],errors=[])
            r.engine.reader.fetch=read
            planner=patch.object(model_bridge,'run',return_value={'value':{'routes':[]}})
            planner.start();self.addCleanup(planner.stop)
            payload=dict(op='poll',window='test',interests='学习',semantic=False)
            try:
                r.handle(payload)
                self.assertTrue(r.alive())
                r.handle(dict(op='launch',id='realcase',topic='文字资料',cfg=dict(ai=True,sites=['github']),window='test'))
                self.assertTrue(ready.wait(3))
                r.handle(dict(window='test',op='leave'));self.assertFalse(r.leases);self.assertTrue(r.alive())
                resume.set()
                for _ in range(60):
                    if r.engine.jobs['realcase']['spent']:break
                    time.sleep(.05)
                self.assertEqual(r.engine.jobs['realcase']['spent'],1)
                r.handle(dict(window='test',op='pause',id='realcase'))
                r.pause_all(True);r.handle(payload);self.assertFalse(r.alive())
            finally:resume.set();r.close()
            other=Research(tmp,video_source=lambda:[])
            try:
                other.handle(payload);self.assertFalse(other.alive())
                other.pause_all(False);self.assertTrue(other.alive())
                self.assertEqual(other.engine.jobs['realcase']['status'],'paused')
            finally:other.close()

if __name__=='__main__':unittest.main()

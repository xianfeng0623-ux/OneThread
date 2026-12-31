"""Isolated ledger, checkpoint and work-conserving queue regressions."""
import concurrent.futures,sqlite3,tempfile,threading,unittest
from pathlib import Path
from unittest.mock import patch
import model_bridge as model
from frontier import Frontier
from investigator import choices
from verification import now

class Quota(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(dir=Path(__file__).parent/'runtime',ignore_cleanup_errors=True)
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        p=patch.object(model,'LEDGER',self.root/'usage.sqlite')
        p.start();self.addCleanup(p.stop)
        self.e=Frontier(self.root);self.addCleanup(self.e.close)
        self.e.set_interest('学习和研究问题')
        self.cfg=dict(ai=True,sites=['bilibili'],limit=10)
    def launch(self,key,auto=False):
        j=self.e.launch(key,key,self.cfg,False,auto=auto)
        self.e.rescreen(j)
        return j,j['front'][0]
    def test_old_usage_and_concurrent_reserve(self):
        with sqlite3.connect(model.LEDGER) as c:
            c.execute("create table uses(day text,kind text,ts text default current_timestamp)")
            c.execute("insert into uses(day,kind) values (date('now','localtime'),'mine')")
        c.close()
        model.configure(10,30)
        with concurrent.futures.ThreadPoolExecutor(9) as p:
            self.assertEqual(sum(p.map(lambda _:model.reserve('audit',10)[1],range(22))),6)
        self.assertEqual(model.budget(10)['protected'],3)
        with model.charging('study'):
            self.assertEqual([model.reserve('mine',10)[1] for _ in range(4)],[True]*3+[False])
        with model.charging('question'):
            self.assertEqual(model.reserve('audit',10),(10,True))
        self.assertEqual(model.reserve('chat',10),(10,True))
        self.assertEqual(model.budget(10)['used'],10)
        self.assertEqual(model.reserve('atlas',10),(10,False))
    def test_root_is_not_blocked_by_empty_wallet(self):
        model.configure(1,0);model.reserve('atlas',1)
        j,b=self.launch('first')
        self.assertEqual(model.lane_for(j,b),'question')
        def fake(j,b):
            with model.charging(model.lane_for(j,b)):
                self.assertTrue(model.reserve('plan',1)[1])
            b.update(stage='complete',status='complete')
            self.e.add(j,'continuation','continuation',b['id'],'auto')
        with patch.object(self.e,'advance',fake):
            self.e.dispatch()
            for f in list(self.e.live.values()):f.result(timeout=3)
        self.e.dispatch()
        self.assertEqual(j['status'],'quota')
        self.assertEqual(model.budget(1)['questions'],1)
        self.assertGreater(j['delay'],now())
        self.e.again(b)
        self.assertEqual(model.lane_for(j,b),'study')
    def test_first_review_cannot_pay_for_next_branch(self):
        j,b=self.launch('question')
        first=dict(statement='source material',route=b['id'])
        self.assertEqual(self.e.review_lane(j,first),'question')
        first['initialReviewDone']=True
        self.assertEqual(self.e.review_lane(j,first),'study')
        _,auto=self.launch('other',True)
        self.assertFalse(auto.get('firstTurn',False))
    def verify_threads(self,slots):
        self.e.prefs=choices(dict(self.cfg,studySlots=slots))
        for i in range(4):
            self.launch('study'+str(i))
            self.launch('world'+str(i),True)
        gate=threading.Barrier(3,timeout=4)
        def step(j,b):
            gate.wait()
            return threading.current_thread().name.split('_')[0]
        with patch.object(self.e,'advance',step):
            self.e.dispatch()
            groups=[f.result(timeout=6) for f in self.e.live.values()]
            self.assertCountEqual(groups,['study']*slots+['world']*(3-slots))
    def test_two_personal(self):self.verify_threads(2)
    def test_two_autonomous(self):self.verify_threads(1)
    def test_invalid_settings(self):
        for cfg in [dict(studySlots=0),dict(studySlots=3),dict(studyReserve=101),dict(studyReserve=-1)]:
            with self.assertRaises(ValueError):choices(cfg)
    def test_protected_slots_can_be_spent_early(self):
        model.configure(10,30)
        with model.charging('study'):
            for _ in range(4):model.reserve('mine',10)
        self.assertEqual(model.budget(10)['shared'],6)
        self.assertEqual(model.budget(10)['protected'],0)
    def test_gateway_reservation_by_real_caller(self):
        import contextlib,flash_client
        model.configure(10,0)
        for _ in range(10):self.assertTrue(model.reserve('mine',10)[1])
        j,b=self.launch('aRealQuestion')
        b['status']='running'
        with patch.object(flash_client,'connect',side_effect=lambda target:contextlib.nullcontext(None)),patch.object(
                flash_client,'ask',return_value=({'summary':'ok'},{})) as provider:
            for k in ('plan','mine','audit'):
                self.assertEqual(self.e.ask(j,b,k,{}),{'summary':'ok'})
            b.update(stage='complete',status='complete')
            child=self.e.add(j,'NextClue','NextClue',b['id'],'new clue')
            child['status']='running'
            with self.assertRaises(InterruptedError):self.e.ask(j,child,'mine',{})
            self.assertEqual(provider.call_count,3)
            self.assertEqual(model.budget(10)['questions'],3)
            self.assertEqual(model.budget(10)['used'],10)
    def test_vector_cache_offline(self):
        import semantic_index
        if not semantic_index.ready():self.skipTest('本机向量文件未安装')
        library=[{'id':'a','name':'空间站','quote':'研究近地轨道上的宇航员生活和太空实验。'},
                 {'id':'b','name':'声音克隆','quote':'从一段录音提取音色并生成相同声线的语音。'}]
        for i in (2,0):
            data=semantic_index.search(self.root,'如何复刻一个人的嗓音',library)
            self.assertEqual(data['items'][0]['id'],'b')
            self.assertEqual(data['indexed'],i)
    def test_world_can_borrow_two_idle_threads(self):
        self.e.prefs=choices(dict(self.cfg,studySlots=2))
        for i in range(3):self.launch('world'+str(i),True)
        gate=threading.Barrier(3,timeout=4)
        with patch.object(self.e,'advance',lambda j,b:gate.wait()):
            self.e.dispatch()
            for f in self.e.live.values():f.result(timeout=5)
            self.assertEqual(self.e.workload(),{'study':0,'world':3})



"""Offline tests for source safety and per-study quotas. Never contact a provider."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile,time,unittest
from unittest.mock import patch
import study_policy as policy, model_bridge as meter, bili_origin as bili
class Limits(unittest.TestCase):
    def setUp(self):
        directory=Path(__file__).resolve().parent/'runtime'
        directory.mkdir(exist_ok=True)
        td=tempfile.TemporaryDirectory(dir=directory)
        self.addCleanup(td.cleanup)
        stub=patch.object(meter,'LEDGER',Path(td.name)/'test.db')
        stub.start();self.addCleanup(stub.stop)
        self.job={'id':'case','findings':[]}
    def test_concurrent(self):
        j=self.job
        policy.configure(j,dict(calls=4))
        def reserve(i):
            with meter.charging('study' if i%2 else 'background'),meter.scope_meter(j):
                return meter.reserve('mine',500)[1]
        with ThreadPoolExecutor(8) as pool:
            self.assertEqual(sum(pool.map(reserve,range(24))),4)
        self.assertTrue(policy.cause(j))
        with meter.scope_meter(j),meter.charging('study'):
            self.assertIn('本题探索次数已用完',meter.blocked_reason(500))
        with meter.scope_meter(j),meter.charging('question'):
            self.assertTrue(meter.reserve('first',500)[1])
            self.assertTrue(meter.reserve('chat',500)[1])
        self.assertEqual(policy.progress(j)['used'],4)
        policy.configure(j,dict(calls=1))
        self.assertTrue(reserve(1));self.assertFalse(reserve(1))
        j['goalId']='second'
        self.assertEqual(meter.per_study(policy.scope(j)),0)
    def test_conditions(self):
        j=self.job
        for item in [dict(calls=-1),dict(calls=True),dict(quiet=1.1),dict(until=int(time.time())-1),dict(mode='bad')]:
            with self.assertRaises(ValueError):policy.configure(j,item)
        policy.configure(j,dict(quiet=2,exclude=['词条甲']))
        b=dict(label='词条甲',status='ready',stage='preview',ref={'quote':'abc'})
        j['front']=[b]
        policy.check_pending(j);self.assertEqual(b['status'],'archive')
        j['studyPolicy']['exclude']=[]
        policy.check_pending(j);self.assertEqual(b['status'],'ready')
        j['studyPolicy']['idle']=2
        self.assertTrue(policy.cause(j))
    def test_local_filters_and_fragment(self):
        j=self.job
        policy.configure(j,dict(exclude=['无学生资格']))
        def item(name,text):return dict(label=name,ref={'quote':text},stage='preview',status='ready')
        j['front']=[item('学生券','每学年一次'),item('的大模型','硅基流动的大模型支持多种服务。'),item('的原文','上文未提到对象')]
        self.assertTrue(policy.check_pending(j))
        self.assertFalse(policy.check_pending(j))
        blocked,repaired,unknown=j['front']
        self.assertEqual(blocked['status'],'archive')
        self.assertEqual(repaired['q'],'硅基流动')
        self.assertEqual(unknown['status'],'archive')
    def test_support(self):
        a=dict(source='v2ex',thread='xx',id='one',text='细节',title='一',quote='原文',url='https://example.org')
        self.job['findings']=[dict(state='有独立印证',support=[a],full_support=[])]
        policy.configure(self.job,dict(sources=1))
        self.assertFalse(policy.cause(self.job))
        self.job['findings'][0]['full_support']=['one']
        self.assertTrue(policy.cause(self.job))
    def test_origin(self):
        v='https://www.bilibili.com/video/BV1E7wtzaEdq/'
        self.assertEqual(bili.destination(v+'?track=test&t=139.8&p=2#reply123'),v+'?p=2&t=139#reply123')
        for bad in [v.replace('.com','.com.fake'),v.replace('https','http'),v+' #other',v+'?t=-2',v.replace('www.','user@www.')]:
            with self.assertRaises(ValueError):bili.destination(bad)
    def test_international_refs(self):
        from verification import independent
        import open_readers as reader
        row=dict(source='youtube',thread='abcde123456',title='A',url='https://www.youtube.com/watch?v=abcde123456',text='first material',quote='first material')
        other=dict(row,thread='abcde123457',title='B',text='other opinion',quote='other opinion',url='https://www.youtube.com/watch?v=abcde123457')
        self.assertTrue(independent(row,other))
        self.assertFalse(independent(row,dict(other,thread=row['thread'])))
        self.assertFalse(independent(dict(row,source='telegram',thread='example/1'),dict(other,source='telegram',thread='example/2')))
        hit=dict(row,kind='snippet')
        with patch.dict('os.environ',YOUTUBE_API_KEY=''),patch.object(reader,'ydl',return_value={'comments':[dict(id='abc12',text='a public reply'),dict(id='bad&url',text='reject')]}), patch('youtube_transcript_api.YouTubeTranscriptApi.list',side_effect=RuntimeError):
            issues=[]
            docs=list(reader.yt_read(hit,{},issues,lambda:True))
            self.assertEqual(len(docs),1)
            self.assertEqual(docs[0]['kind'],'comment')
            self.assertTrue(docs[0]['url'].endswith('&lc=abc12'))
            self.assertTrue(issues)
    def test_source_secrets(self):
        import source_accounts as accounts
        self.assertEqual(accounts.names('@TeLeGram,telegram'),['telegram'])
        for bad in ['../out','https://t.me/telegram','1234','username&x']:
            with self.assertRaises(ValueError):accounts.names(bad)
        with patch.object(accounts,'FILE',meter.LEDGER.parent/'test.dpapi'):
            accounts.save(dict(tgSession='neverexpose',youtubeKey='sensitive'))
            for mark in ['neverexpose','sensitive']:
                self.assertNotIn(mark,str(accounts.info()))
                self.assertNotIn(mark.encode(),accounts.FILE.read_bytes())
            self.assertTrue(accounts.info()['tg'])
            self.assertTrue(accounts.info()['youtube'])


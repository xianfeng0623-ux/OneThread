"""Per-space B 站 routing using synthetic credentials and isolated platform fixtures."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import bili_origin
import bili_profiles as profiles
import source_accounts as accounts
import live_sources
import platform_log

def login(action,**kw):
    if action=='generate':return dict(url='https://passport.bilibili.com/fixture',key='local-qr',expiresAt=1)
    if action=='check':return dict(authenticated=True)
    return dict(status='success',credentials=dict(sessdata='sample-cookie',bili_jct='sample-form'))

class BiliProfiles(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        for p in (patch.object(accounts,'FILE',self.root/'accounts.dpapi'),patch.object(profiles,'_challenge',None)):
            p.start();self.addCleanup(p.stop)
        self.reader=live_sources.Collector(self.root/'reader')
        self.reader.journal=platform_log.Journal(self.root/'journal.sqlite')

    def command(self,op,mode='dedicated',**d):
        args=dict(revision=accounts.info()['bili']['revision'],op='bili-'+op,mode=mode)
        return accounts.command({**args,**d})

    def connect(self,mode='dedicated'):
        with patch.object(profiles,'sdk',side_effect=lambda a,*args:login(a)):
            qr=self.command('start',mode)
            self.assertNotIn('local-qr',str(qr))
            profiles._challenge['after']=0
            result=self.command('poll',mode,loginId=qr['loginId'])
            self.assertTrue(result['profile']['ready'][mode])
            self.assertNotIn('sample-cookie',str(result))

    def test_separate_consent_and_origin(self):
        self.connect()
        self.assertEqual(profiles.resolve()[0][2],'legacy')
        self.command('profile')
        self.assertEqual(profiles.resolve(True)[0][2],'public')
        self.command('profile',feed=True)
        stamp,auth=profiles.resolve(True)
        self.assertEqual(auth['sessdata'],'sample-cookie')
        self.assertNotIn('sample-cookie',str(accounts.info()))
        self.assertNotIn(b'sample-cookie',accounts.FILE.read_bytes())
        with patch.object(bili_origin,'open_original') as opener:
            accounts.command(dict(op='origin',url='https://www.bilibili.com/video/BV11A22b33c4/?p=2'))
            self.assertEqual(opener.call_args.args[1:3],('dedicated',auth))
        self.connect()
        self.assertFalse(profiles.current(stamp,True))
        self.assertIsNone(profiles.resolve(True)[1])
        self.command('remove')
        self.assertEqual(profiles.resolve()[0][2],'public')
        with self.assertRaises(ValueError):self.command('profile')

    def test_old_login_cannot_write_after_space_or_account_change(self):
        with patch.object(profiles,'sdk',side_effect=lambda a,*args:login(a)) as sdk:
            first=self.command('start')
            self.command('cancel',loginId=first['loginId'])
            with self.assertRaises(ValueError):self.command('poll',loginId=first['loginId'])
            second=self.command('start')
            profiles._challenge['after']=0
            with patch.object(accounts,'FILE',self.root/'new.dpapi'):
                with self.assertRaises(ValueError):self.command('poll',loginId=second['loginId'])
            def switched(action,params):
                self.command('profile','public')
                return login(action)
            sdk.side_effect=switched
            with self.assertRaises(ValueError):self.command('poll',loginId=second['loginId'])
            self.assertFalse(accounts.info()['bili']['ready']['dedicated'])

    def test_no_implicit_legacy_and_inflight_identity_change(self):
        with patch.object(profiles.knowledge_spaces,'allowed',return_value=False):
            self.assertEqual(profiles.resolve()[0][2],'public')
            with self.assertRaises(ValueError):self.command('profile','legacy')
            self.connect()
            self.command('profile')
            def switch(op,args,folder,stamp):
                self.assertEqual(stamp[2],'dedicated')
                self.command('profile','public')
                return {},[dict(source='bilibili',body='late private data',title='fixture',url='https://example.com')],''
            with patch.object(profiles,'collect',side_effect=switch),patch.object(self.reader,'action') as fallback:
                r=self.reader.fetch('bilibili','fixture',dict(sites=['bilibili']),lambda:True,lambda _:None)
                fallback.assert_not_called()
                self.assertNotIn('late private data',str(r))
                self.assertIn('身份已变化',str(r))
        self.assertEqual(self.reader.journal.view()['rows'][0]['mode'],'独立会话')

    def test_selected_hits_bound_to_read_identity(self):
        self.command('profile','public')
        candidate=dict(source='bilibili',thread='BV11A22b33c4',uid='x',body='sensor',title='sensor',
                       url='https://www.bilibili.com/video/BV11A22b33c4/')
        with patch.object(profiles,'collect',return_value=({},[candidate],'')) as call:
            hit=self.reader.fetch('bilibili','sensor',dict(_discover=True),lambda:True,lambda _:None)
            self.assertTrue(hit['candidates'])
            self.assertEqual(hit['log'][0]['accessMode'],'公开')
            self.connect()
            self.command('profile')
            stale=self.reader.fetch('bilibili','sensor',dict(_selection=hit['candidates'],_lookup=hit['log']),
                                    lambda:True,lambda _:None)
            call.assert_called_once()
            self.assertIn('身份已变化',str(stale))
            self.assertEqual(stale['rows'],[])

    def test_temporary_window_never_falls_back_to_guest(self):
        from unittest.mock import MagicMock
        with patch('playwright.sync_api.sync_playwright') as pw:
            ctx=MagicMock()
            pw.return_value.__enter__.return_value.chromium.launch.return_value.new_context.return_value=ctx
            response=ctx.request.get.return_value
            response.ok=True
            response.json.return_value={'code':-101}
            url='https://www.bilibili.com/video/BV11A22b33c4/?p=2&t=77#reply6'
            self.assertEqual(bili_origin.browse(url,True,'dedicated','sample-cookie'),3)
            self.assertEqual(ctx.add_cookies.call_args.args[0][0]['value'],'sample-cookie')
            ctx.new_page.assert_not_called()
            response.json.return_value={'code':0,'data':{'isLogin':True}}
            self.assertEqual(bili_origin.browse(url,True,'dedicated','sample-cookie'),0)
            ctx.reset_mock()
            self.assertEqual(bili_origin.browse(url,True,'public'),0)
            ctx.add_cookies.assert_not_called()
            ctx.request.get.assert_not_called()

    def test_ordinary_homepage_extracts_only_video_cards(self):
        body="""<script>private history</script><a href="/account">我的收藏</a>
          <a href="https://unknown.example/video/BV11A22b33c4">别的站</a>
          <a href="//www.bilibili.com/video/BV11A22b33c4?track=x"><img alt="测试标题"></a>
          <a href="/video/BV11A22b33c4/" title="测试标题">测试标题</a>
          <a href="/video/BV11A22b33c5">第二条</a>"""
        self.assertEqual(profiles.homepage_cards(body),[dict(bvid='BV11A22b33c4',title='测试标题'),dict(bvid='BV11A22b33c5',title='第二条')])
        with patch.object(profiles,'sdk',side_effect=profiles.Failure('AUTH_REQUIRED')),patch('urllib.request.build_opener') as client:
            with self.assertRaises(profiles.Failure):profiles.feed({'sessdata':'sample-cookie'},'',lambda:True)
            client.assert_not_called()

    def test_real_sdk_with_offline_transport(self):
        # Use a temporary reader entry point with its own local transport, independent
        # of the subprocess environment allowlist. Record each simulated endpoint.
        mock="""
globalThis.fetch=async (url,opts)=>{
 const path=new URL(url).pathname, headers=new Headers(opts.headers);
 const logged=(headers.get('cookie')||'').includes('sample-cookie');
 if(logged!==EXPECT_LOGIN)throw Error('unexpected identity');
 appendFileSync('seen.txt',path+' '+logged+'\\n');
 let data;
 const clip={bvid:'BV11A22b33c4',aid:100,title:'sensor',description:'校准方法',cid:2,desc:'本次调查'};
 if(path.endsWith('/nav'))data={mid:1,isLogin:logged,uname:'demo',wbi_img:{img_url:'https://i.example/'+('a'.repeat(32))+'.png',sub_url:'https://i.example/'+('b'.repeat(32))+'.png'}};
 else if(path.endsWith('/search/type'))data={result:[clip]};
 else if(path.endsWith('/view'))data=clip;
 else if(path.endsWith('/reply'))data={replies:[{rpid:10,content:{message:'评论原文'}}]};
 else throw Error('unrecognized');
 return new Response(JSON.stringify({code:0,data}),{headers:{'content-type':'application/json'}});
};
"""
        root=profiles.BASE
        kit=profiles.HOME/'connectors/node_modules/@bili-agent-kit/core/dist/index.mjs'
        entry=(root/'bili_session.mjs').read_text(encoding='utf8')
        entry=entry.replace('./connectors/cn-research/connectors/node_modules/@bili-agent-kit/core/dist/index.mjs',kit.as_uri())
        worker=(root/'bili_worker.py').read_text(encoding='utf8')
        worker=worker.replace('import bili_profiles as profiles',f"""sys.path.insert(0,{str(root)!r})
import bili_profiles as profiles
profiles.BASE=Path(__file__).resolve().parent""")
        self.assertIn('profiles.BASE=',worker)
        (self.root/'bili_worker.py').write_text(worker,encoding='utf8')
        for mode in ('public','dedicated'):
            if mode=='dedicated':
                self.connect()
            script="import {appendFileSync} from 'node:fs';\nconst EXPECT_LOGIN="+json.dumps(mode=='dedicated')+';\n'+mock+entry
            (self.root/'bili_session.mjs').write_text(script,encoding='utf8')
            self.command('profile',mode)
            with patch.object(profiles,'BASE',self.root):
                stamp,_=profiles.resolve()
                for op,args in [('bili-search',dict(query='sensor')),('bili-read',dict(ref='BV11A22b33c4',sections=['comments']))]:
                    meta,rows,err=profiles.collect(op,live_sources.vine.validate_action(op,args),self.root,stamp)
                    self.assertFalse(err, (mode,op,err,meta))
                    self.assertTrue(rows)
                    self.assertNotIn('sample-cookie',str((meta,rows)))
                    if op=='bili-read':self.assertEqual(rows[-1]['body'],'评论原文')
        seen=(self.root/'seen.txt').read_text()
        for mode in ('true','false'):
            for path in ('/search/type','/view','/reply'):self.assertIn(path+' '+mode,seen)

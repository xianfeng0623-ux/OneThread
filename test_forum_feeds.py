"""HTTP, accounts and model responses are isolated in these public-source contract tests."""
import unittest
from unittest.mock import patch
import httpx
import open_readers as readers
import forum_feeds as feeds
import public_forums as forums
import roam_preflight as pre


class Forums(unittest.TestCase):
    def test_registry_and_search(self):
        self.assertFalse({'youtube','reddit','telegram'} & set(pre.rs.SITES))
        for site,(name,base) in forums.DISCOURSE.items():
            self.assertEqual(pre.FEEDS[name],(site,site))
            with patch.object(readers,'data',return_value=dict(
                    topics=[dict(id=77,title='new'),dict(id=78,title='hidden',visible=False)],
                    posts=[dict(topic_id=77,blurb='<b>example</b>',username='Poster')])) as get:
                hits=list(readers.discover(site,'example',{},[]))
                get.assert_called_once_with(base+'/search.json',q='example')
                self.assertEqual([(h['url'],h['body'],h['author']) for h in hits],[(base+'/t/77','example','Poster')])
                self.assertEqual(forums.follow_key(site,hits[0]),site+':77')

    def test_deep_hit_and_explicit_parent_are_retained(self):
        import verification
        def post(n,**kw):return dict(post_number=n,cooked=f'<p>floor {n} example</p>',**kw)
        def window(*posts):return dict(id=77,post_stream=dict(posts=list(posts)))
        search=dict(topics=[dict(id=77,title='example')],posts=[dict(topic_id=77,post_number=803,blurb='example')])
        with patch.object(readers,'data',side_effect=[search, window(*(post(i) for i in range(1,25))),
                window(post(803,reply_to_post_number=63),post(64,hidden=True),post(511,topic_id=6)), window(post(63))]) as get:
            hit=next(readers.discover('rust','example',{},[]))
            self.assertTrue(hit['url'].endswith('/77/803'))
            rows=list(readers.read('rust',hit,{},[],lambda:True))
            self.assertEqual([r['postNumber'] for r in rows[:3]],[803,63,1])
            self.assertEqual(len(rows),24)
            self.assertEqual(rows[0]['replyKey'],verification.identity(rows[1]))
            self.assertTrue(get.call_args.args[0].endswith('/77/63.json'))
            public=verification.public(verification.sample(rows[:2],'example'))
            self.assertEqual(public[0]['replyTo'],63)
            self.assertNotIn('replyKey',public[0])

    def test_deep_hit_respects_pause_and_rejects_bad_floor(self):
        hit=dict(thread='77',title='example',postNumber=803)
        with patch.object(readers,'data',return_value=dict(id=77)) as get:
            with self.assertRaises(InterruptedError):
                list(readers.read('rust',hit,{},[],iter([True,False]).__next__))
            with self.assertRaises(readers.ReadError):
                list(readers.read('rust',dict(hit,postNumber='1/../3'),{},[],lambda:True))
            self.assertEqual(get.call_count,1)

    def test_do_not_request_untrusted_links_or_unapproved_forum(self):
        with patch.object(readers,'get') as read:
            for url in ['https://discuss.python.org.evil/t/1','https://discuss.python.org/t/2?x=3',
                        'https://forum.arduino.cc/t/2','https://discuss.python.org/t/../../']:
                with self.assertRaises(ValueError):
                    pre.origin_detail(dict(source='Python 论坛',url=url),{'discourse'})
            self.assertEqual(pre.origin_detail(dict(source='Rust 论坛',url='https://users.rust-lang.org/t/4'),{'stack'})[0],[])
            for token in ['stack:NaN','rust:33','stack:1/other','stack:-24']:
                with self.assertRaises(ValueError):feeds.feed('stack',token,lambda:True)
            read.assert_not_called()

    def test_checked_category_redirect(self):
        base=forums.DISCOURSE['arduino'][1]
        target=base+'/c/modules/audio/93.json'
        def resolve(loc,alive=True):
            with patch.object(readers.httpx,'stream',side_effect=None) as send:
                from contextlib import nullcontext
                send.side_effect=[nullcontext(httpx.Response(301,headers={'Location':loc})),
                                  nullcontext(httpx.Response(200,json={'ok':True}))]
                v=readers.data(base+'/c/93.json',category=(base,'93',lambda:alive))
                self.assertEqual(send.call_args.args,('GET',target))
                return v
        self.assertTrue(resolve(target)['ok'])
        for loc in [target.replace('93','94'),target+'?key=1','https://bad.invalid/c/modules/93.json']:
            with self.assertRaises(readers.ReadError):resolve(loc)
        with self.assertRaises(InterruptedError):resolve(target,False)

    def test_stack_backoff_and_answer_attribution(self):
        with patch.object(readers,'_stack_until',{}),patch.object(readers,'data') as read:
            read.side_effect=[
                dict(items=[dict(question_id=5,title='A &amp; B',body='<p>example</p>',owner=dict(display_name='Alex'))]),
                dict(backoff=30,items=[dict(question_id=6,answer_id=1,body='wrong'),
                                       dict(question_id=5,answer_id=2,body='correct')]),
                dict(items=[dict(question_id=5,answer_id=2)]),
                dict(items=[dict(question_id=5,title='same'),dict(question_id=9,title='followup')])]
            row,=feeds.feed('stack','',lambda:True)
            self.assertEqual((row['title'],row['author']),('A & B','Alex'))
            answer,=feeds.evidence('stack',row)
            self.assertEqual(answer['url'],'https://stackoverflow.com/a/2')
            with self.assertRaisesRegex(readers.ReadError,'冷却'):
                feeds.evidence('stack',dict(row,url=forums.link('stack',12)))
            more,=feeds.feed('stack',forums.follow_key('stack',answer),lambda:True)
            self.assertEqual(read.call_args.args[0],'https://api.stackexchange.com/2.3/questions/5/related')
            self.assertEqual(more['title'],'followup')

class LinuxDo(unittest.TestCase):
    def test_guest_public_routes(self):
        import linuxdo_guest as guest
        for path in ['/latest.json','/c/33.json','/t/55/803.json']:
            self.assertEqual(guest.endpoint(guest.ORIGIN+path,{}),path)
        self.assertEqual(guest.endpoint(guest.ORIGIN+'/search.json',{'q':'a&b'}),'/search.json?q=a%26b')
        for path in ['/u/me.json','/t/1/../admin.json','/session','//example.org']:
            with self.assertRaises(ValueError):guest.endpoint(guest.ORIGIN+path,{})
        with patch.object(guest,'read',return_value=dict(topics=[dict(id=7,title='访客样本')],posts=[])):
            hit=next(readers.discover('linuxdo','样本',{},[]))
            self.assertEqual(hit['url'],'https://linux.do/t/7')
        with patch.object(guest,'read',side_effect=guest.GuestUnavailable(guest.NOTICE)):
            with self.assertRaisesRegex(readers.ReadError,'访客窗口'):list(readers.discover('linuxdo','样本',{},[]))

    def test_blocked_is_not_zero(self):
        import linuxdo_guest as guest
        from unittest.mock import MagicMock
        with patch.object(guest,'read',return_value=None),patch.object(httpx,'stream') as stream:
            stream.return_value.__enter__.return_value=MagicMock(status_code=403)
            with self.assertRaisesRegex(readers.ReadError,'访客窗口'):readers.data('https://linux.do/latest.json')

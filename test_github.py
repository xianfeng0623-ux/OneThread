"""GitHub reader, public-only contracts and stop / resume checks. No network."""
import base64, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import httpx
import live_sources as src
from frontier import Frontier,choices
from github_source import GitHubReader,valid
from verification import independent,sample

class PublicReaderTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(dir=Path(__file__).parent/'runtime',ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.dir=Path(tmp.name)
        self.reader=GitHubReader(self.dir)
        self.hits=[]
        original=httpx.Client
        def intercept(request):
            self.assertEqual(request.url.host,'api.github.com')
            self.assertEqual(request.method,'GET')
            self.assertNotIn('authorization',request.headers)
            self.hits.append(request.url.path)
            return self.response(request)
        self.http=patch('github_source.httpx.Client',side_effect=lambda **kw:original(transport=httpx.MockTransport(intercept),**kw))
        self.http.start();self.addCleanup(self.http.stop)
    def fetch(self,q='river',reader=None,alive=lambda:True):
        return (reader or self.reader).fetch(q,alive,lambda _:None,[],src.score)
    def test_public_text_and_replies(self):
        body='A river flows through this project.\n![img](https://example.invalid)\n'+'ghp_'+'z'*34+'\n~~~\ncode\n~~~\n'
        data={
          '/search/repositories':{'items':[dict(full_name='test/river-private',private=True),dict(full_name='test/river')]},
          '/repos/test/river/readme':dict(content=base64.b64encode(body.encode()).decode()),
          '/repos/test/river/issues':[dict(number=2,title='river',body='This will not be read',pull_request={'id':7}),
                    dict(number=3,title='river',body='An issue about water movement',comments=2)],
          '/repos/test/river/issues/3/comments':[dict(id=123,body='An independent looking comment in the same project.')]
        }
        self.response=lambda req:httpx.Response(200,json=data[req.url.path])
        rows=self.fetch()['rows']
        self.assertEqual([x['kind'] for x in rows],['article','post','comment'])
        self.assertTrue(rows[-1]['url'].endswith('3#issuecomment-123'))
        for mask in ('ghp_','example.invalid','code','will not be read'):self.assertNotIn(mask,str(rows))
        samples=[dict(t,quote=t['text']) for t in sample(rows,'river')]
        self.assertFalse(independent(samples[0],samples[1]))
    def test_backoff_is_persistent(self):
        self.response=lambda req:httpx.Response(429,headers={'Retry-After':'120'})
        self.assertTrue(self.fetch()['errors'])
        self.assertIn('暂缓',str(self.fetch(reader=GitHubReader(self.dir))))
        self.assertEqual(len(self.hits),1)
    def test_separate_limits_and_no_redirects(self):
        self.response=lambda req:httpx.Response(403,headers={'x-ratelimit-remaining':'0'})
        self.fetch()
        self.response=lambda req:httpx.Response(302,headers={'Location':'https://example.invalid/'})
        self.fetch('test/river')
        self.assertEqual(self.hits,['/search/repositories','/repos/test/river'])
    def test_disabled_and_cancellation(self):
        self.assertNotIn('github',choices(dict(sites=['zhihu']))['sites'])
        self.assertIn('github',choices({})['sites'])
        with self.assertRaises(InterruptedError):self.fetch(alive=lambda:False)
        self.assertEqual(self.hits,[])
        for s in ('../x','test/..','test/foo?next=1','a/b/c'):self.assertFalse(valid(s))
    def test_exact_long_repo_skips_rewrite(self):
        e=Frontier(self.dir);self.addCleanup(e.close)
        key='demo-org/very-long-repository-name'
        b=e.launch('repo',key,dict(sites=['github'],ai=True),False)['front'][0]
        self.assertEqual((b['stage'],b['q']),('search',key))
    def test_bad_input_ignored(self):
        self.response=lambda req:httpx.Response(200,json={'items':[None,'',{},dict(full_name='../bad'),dict(full_name='secret/demo',private=True)]})
        self.assertFalse(self.fetch()['rows'])
        self.assertEqual(self.hits,['/search/repositories'])

if __name__=='__main__':unittest.main()

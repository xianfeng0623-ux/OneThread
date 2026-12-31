import json,tempfile,unittest,subprocess
from pathlib import Path
from unittest.mock import patch,Mock
import web_search as w,live_sources as src
from verification import independent

class WebSearch(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(dir=w.ROOT/'runtime',ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        for m in [patch.object(w,'FILE',self.root/'key.dpapi'),patch.object(w,'CACHE',{}),patch.object(w,'HISTORY',[]),
                  patch('retrieval.vector_scores',return_value={})]:
            m.start();self.addCleanup(m.stop)
        self.source=src.Collector(self.root/'temp')
        self.settings=dict(op='save',order=['exa'],keys={'exa':'private-fixture'},mode='quick')
        self.reply={'items':[dict(url='https://example.org/one?utm_source=x',title='Test solar',text='solar panel documentation',provider='exa'),
                             dict(url='https://example.org/one',title='Test solar',text='solar panel',provider='tavily')],
                    'logs':[dict(id='exa',calls=1,ms=99,count=2,error='')]}
    def fetch(self,**cfg):
        return self.source.fetch('web','solar',cfg,lambda:True,lambda s:None)
    def test_config_and_empty_offline(self):
        with patch.object(w,'invoke') as f:
            self.assertFalse(w.ready())
            r=w.command(self.settings)
            self.assertTrue(w.ready())
            self.assertNotIn('private-fixture',str(r))
            self.assertNotIn(b'private-fixture',w.FILE.read_bytes())
            self.assertEqual(w.load()['keys'],self.settings['keys'])
            self.assertFalse(self.fetch()['rows'])
            w.command(dict(op='save',mode='quick',order=[],clear=['exa']))
            self.assertFalse(w.ready());f.assert_not_called()
    def test_query_and_cache(self):
        w.command(self.settings)
        with patch.object(w,'invoke',return_value=self.reply) as f:
            self.assertEqual(len(self.fetch(_oneShot=True)['rows']),1)
            self.assertEqual(self.fetch(_oneShot=True)['rows'][0]['url'],'https://example.org/one')
            self.assertTrue(w.HISTORY[0]['cached'])
            f.assert_called_once()
            self.fetch(_oneShot=True,_webMode='deep')
            self.assertEqual(f.call_args.args[0]['mode'],'deep')
            self.assertNotIn('private-fixture',str(w.command({'op':'state'})))
    def test_discovery_and_extraction(self):
        w.command({**self.settings,'order':['tavily'],'keys':{'tavily':'fixture'},'extract':'tavily','background':True})
        with patch.object(w,'invoke',return_value=self.reply) as f,patch.object(w,'extract',return_value='actual webpage text') as ex:
            r=self.fetch(_discover=True)
            self.assertEqual(r['candidates'][0]['kind'],'网页摘要')
            ex.assert_not_called()
            v=self.fetch(_selection=r['candidates'],_lookup=r['log'])
            self.assertEqual(v['rows'][0]['kind'],'网页正文')
            f.assert_called_once();ex.assert_called_once()
            self.assertFalse(independent(r['candidates'][0],v['rows'][0]))
    def test_key_not_reused_for_new_gateway(self):
        w.command(dict(op='save',order=['grok'],keys={'grok':'sample'},mode='quick'))
        with self.assertRaises(ValueError):w.command(dict(op='save',order=['grok'],endpoint='https://example.org',mode='quick'))
    def test_invalid_and_internal_links(self):
        for s in ['https://127.0.0.1/','https://localhost/','file:///a','http://example.org','https://example.org@localhost/']:
            self.assertFalse(w.safe_url(s))
        self.assertFalse(w.GITHUB.fullmatch('https://github.com/org/repo/issues/1?key=123'))
    def test_node_routing(self):
        r=subprocess.run([w.node(),'--test',str(w.BRIDGE.with_name('offline.test.mjs'))],
            creationflags=subprocess.CREATE_NO_WINDOW,timeout=25,capture_output=True)
        self.assertEqual(r.returncode,0,r.stdout[:1500])

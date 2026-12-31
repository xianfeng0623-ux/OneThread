"""No external connections. The only model responses here come from a mock transport."""
import contextlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
import win32crypt
import agent_models as profiles
import flash_client
import model_bridge as bridge
import research_api

class AgentModels(unittest.TestCase):
    def setUp(self):
        stack=contextlib.ExitStack()
        self.addCleanup(stack.close)
        folder=Path(stack.enter_context(tempfile.TemporaryDirectory(dir=profiles.ROOT/'runtime')))
        stack.enter_context(patch.object(profiles,'FILE',folder/'providers.json'))
        stack.enter_context(patch.object(profiles,'LEGACY',folder/'fake.dpapi'))
        stack.enter_context(patch.object(bridge,'LEDGER',folder/'use.sqlite'))
        # Isolate the local gateway probe as well as the HTTP transport.
        stack.enter_context(patch.object(flash_client,'_last_ready',0.0))
        self.probe=stack.enter_context(patch.object(flash_client.socket,'create_connection'))
        self.send=stack.enter_context(patch.object(httpx.Client,'send',autospec=True,side_effect=AssertionError('network disabled')))
        profiles.LEGACY.write_bytes(win32crypt.CryptProtectData(b'unit-dummy','unit-test',None,None,None,1))
        self.input=profiles.command({'op':'get'})
        self.input.update(op='save')

    def test_complete_mapping_and_no_discovery(self):
        self.assertEqual(profiles.KINDS,set(bridge.PROMPTS))
        profiles.command(self.input)
        for role in profiles.KINDS:
            route=profiles.resolve(role)
            self.assertEqual(route['model'],profiles.ORIGINAL)
            self.assertEqual(route['effort'],'off')
            self.assertEqual(profiles.token(route),'unit-dummy')
        self.send.assert_not_called()

    def test_read_catalog_is_explicit_bounded_and_does_not_save(self):
        data=dict(op='listModels',revision=self.input['revision'],url='http://localhost:12345/v1/chat/completions',key='unit-dummy')
        def respond(client,request,**kw):
            self.assertEqual(str(request.url),'http://localhost:12345/v1/models')
            self.assertEqual(request.method,'GET')
            self.assertFalse(request.content)
            self.assertEqual(request.headers.get('Authorization'),'Bearer unit-dummy')
            self.assertFalse(client.follow_redirects)
            return httpx.Response(200,json=dict(data=[dict(id='lab/chat:1'),dict(id='lab/chat:1'),dict(id='unit-dummy'),dict(id='<evil>'),dict(id='abc',note='x')]))
        self.send.side_effect=respond
        self.assertEqual(profiles.command(data),dict(models=['lab/chat:1','abc'],partial=True))
        self.assertFalse(profiles.FILE.exists())
        self.assertFalse(bridge.LEDGER.exists())
        self.send.assert_called_once()

    def test_catalog_stored_key_bound_to_exact_endpoint(self):
        cfg=profiles.command(self.input)
        p=cfg['providers'][0]
        data=dict(op='listModels',revision=cfg['revision'],url=p['url'],id=p['id'])
        for patch in (dict(url='https://other.invalid/v1'),dict(revision='stale'),dict(id='missing')):
            with self.assertRaises(profiles.ConfigError):profiles.command({**data,**patch})
        self.send.assert_not_called()
        keys=[]
        def reply(client,request,**kw):
            keys.append(request.headers.get('Authorization'))
            return httpx.Response(200,json=['model'])
        self.send.side_effect=reply
        profiles.command(data)
        profiles.command(dict(data,clearKey=True,url='https://other.invalid/v1'))
        self.assertEqual(keys,['Bearer unit-dummy',None])

    def test_catalog_status_or_invalid_response_hides_server_content(self):
        data=dict(op='listModels',url='https://example.invalid/v1',revision=self.input['revision'])
        for status,msg in [(401,'无权'),(429,'限流'),(302,'跳转'),(404,'404'),(200,'兼容')]:
            self.send.side_effect=lambda *a,**kw:httpx.Response(status,text='private-output')
            with self.assertRaisesRegex(profiles.ConfigError,msg) as cm:profiles.command(data)
            self.assertNotIn('private-output',str(cm.exception))
        self.send.side_effect=lambda *a,**kw:httpx.Response(200,content=b'a'*4_000_001)
        with self.assertRaisesRegex(profiles.ConfigError,'过大'):profiles.command(data)

    def test_redaction_conflict_and_endpoint_binding(self):
        p=self.input['providers'][0]
        p.update(key='unit-fake-secret',url='https://example.invalid/v1/chat/completions')
        saved=profiles.command(self.input)
        self.assertTrue(saved['providers'][0]['hasKey'])
        self.assertNotIn('unit-fake-secret',json.dumps(saved)+profiles.FILE.read_text(encoding='utf8'))
        self.assertEqual(profiles.token(profiles.resolve('mine')),'unit-fake-secret')
        with self.assertRaises(profiles.ConfigError):profiles.command(self.input)
        saved.update(op='save')
        saved['providers'][0]['url']='https://other.invalid/v1'
        with self.assertRaises(profiles.ConfigError):profiles.command(saved)
        self.assertEqual(profiles.resolve('chat')['url'],'https://example.invalid/v1')
        saved['providers'][0]['clearKey']=True
        profiles.command(saved)
        self.assertEqual(profiles.token(profiles.resolve('chat')),'')
        self.send.assert_not_called()

    def test_unsupported_addresses_and_invalid_assignments(self):
        for u in ['https://x.invalid/?token=value','https://user:pwd@example.invalid','http://external.invalid','file:///missing']:
            with self.assertRaises(profiles.ConfigError):profiles.endpoint(u)
        self.input['roles']['chat']=dict(provider='local',model='unknown',effort='off')
        with self.assertRaises(profiles.ConfigError):profiles.command(self.input)
        self.assertFalse(profiles.FILE.exists())
        with self.assertRaises(profiles.ConfigError):profiles.resolve('mine',self.input['default'])
        self.send.assert_not_called()

    def test_offline_gateway_does_not_charge(self):
        profiles.command(self.input)
        self.probe.side_effect=ConnectionRefusedError()
        with bridge.charging('study'):
            result=bridge.run('mine',{},5)
        self.assertIn('未响应',result['error'])
        self.assertEqual(bridge.budget(5)['study'],0)
        self.probe.assert_called_once()
        self.send.assert_not_called()

    def test_real_call_path_with_simulated_responses(self):
        other=dict(provider='local',model='buddy:deepseek-v4-pro',effort='max')
        self.input['roles']['mind_design']=other
        profiles.command(self.input)
        bodies=[]
        def simulate(client,request,**kwargs):
            bodies.append(json.loads(request.content))
            return httpx.Response(200,request=request,json={'model':'served-alias','choices':[
              {'message':{'content':'{"ok":true}'},'finish_reason':'stop'}]})
        self.send.side_effect=simulate
        res=bridge.run('chat',{},5,override={**other,'effort':'low'})
        self.assertEqual(res['reported'],'served-alias')
        self.assertEqual(res['used'],0)
        with bridge.charging('study'):
            bridge.run('mind_design',{},5)
            bridge.run('mind_sort',{},5)
        self.assertEqual([b['model'] for b in bodies],[other['model'],other['model'],profiles.ORIGINAL])
        self.assertEqual([b.get('reasoning_effort') for b in bodies],['low','max',None])
        self.assertEqual([b['thinking']['type'] for b in bodies],['enabled','enabled','disabled'])
        self.assertEqual(bridge.budget(5)['study'],2)
        self.assertEqual(self.send.call_count,3)

    def test_parameters(self):
        for mode,levels in profiles.EFFORTS.items():
            for effort in levels:
                req=flash_client.payload(dict(mode=mode,effort=effort,model='mock'),'',{},500)
                if mode!='deepseek' or effort=='default':self.assertNotIn('thinking',req)
                if effort=='default':self.assertNotIn('reasoning_effort',req)
                if mode=='plain':self.assertNotIn('response_format',req)
                if mode=='openai' and effort!='default':
                    self.assertEqual(req['reasoning_effort'],'none' if effort=='off' else effort)
        self.send.assert_not_called()


    def test_session_meter_only_counts_dispatched_requests(self):
        self.send.side_effect=lambda *a,**kw:httpx.Response(200,json={'choices':[{'message':{'content':'{"report":"记录"}'}}]},request=httpx.Request('POST','http://localhost/'))
        with bridge.working('session-forest'),bridge.charging('study'):
            bridge.run('guide_report',{},5)
            bridge.run('audit',{},5)
            bridge.run('missing',{},5)
        with bridge.working('session-lake'),bridge.charging('study'):
            bridge.run('mine',{},5)
        counts=bridge.work_usage({'session-forest','session-lake'})
        self.assertEqual(counts['session-forest']['calls'],2)
        self.assertEqual(counts['session-lake']['calls'],1)
        self.assertEqual(bridge.budget(5)['study'],3)
        self.assertEqual(self.send.call_count,3)

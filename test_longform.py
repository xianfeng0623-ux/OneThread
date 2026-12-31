"""Offline writing with an isolated study, fake transport and a real UI."""
import contextlib
from copy import deepcopy
import json
import os
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

import agent_models as profiles
import build
import longform
import model_bridge as model
from frontier import Frontier
from research_api import Research
from test_collaboration import seed
from test_conversations_ui import sync_playwright


class Articles(unittest.TestCase):
    def setUp(self):
        stack=contextlib.ExitStack()
        self.addCleanup(stack.close)
        folder=Path(stack.enter_context(tempfile.TemporaryDirectory()))
        stack.enter_context(patch.object(profiles,'FILE',folder/'models.json'))
        stack.enter_context(patch.object(profiles,'LEGACY',folder/'fake.dpapi'))
        stack.enter_context(patch.object(model,'LEDGER',folder/'ledger.sqlite'))
        self.e=e=Frontier(folder)
        stack.callback(e.close)
        e.can_semantic=True
        self.owner=SimpleNamespace(engine=e,closing=False)
        self.j=seed(e)
        self.j['status']='paused'
        self.f=self.j['findings'][0]
        self.f.update(at=1,state='有独立印证')
        self.f['support'].append(dict(self.f['support'][0],id='other',thread='2',
            title='林业手册',quote='复测时应记录样地的边界',text='复测时应记录样地的边界',url='https://example.invalid/manual'))
        self.base=dict(window='demo',block=False,semantic=True,id='forest')
        self.choice=dict(profiles.initial()['default'])
        self.paper=dict(title='观察林冠变化，先划清样地边界',sections=[
            dict(heading='观察记录',type='事实',refs=[1],text='观察站可以用于复核林冠高度。'),
            dict(heading='如何复测',type='分析',refs=[2],text='需要核对样地边界。'),
            dict(heading='悬而未决',type='未知',refs=[1,2],text='没有提供树高的测量间隔。')])
        self.connect=stack.enter_context(patch.object(model.flash,'connect',return_value=contextlib.nullcontext(object())))
        self.ask=stack.enter_context(patch.object(model.flash,'ask',return_value=(self.paper,{})))

    def preview(self):
        return Research.handle(self.owner,dict(self.base,op='article-preview'))

    def send(self,p,**kwargs):
        d=dict(self.base,op='article-write',stamp=p['stamp'],choice=self.choice,revision='initial',confirm=True)
        return Research.handle(self.owner,{**d,**kwargs})

    def test_existing_local_original_without_ai_inference(self):
        from verification import identity
        r=dict(source='bilibili',kind='article',title='河边林地复测记录',uid='long-source',
               thread='55',body='复测结果。'*120,author='样本作者',url='https://example.invalid/article')
        self.e.store(self.j,[r])
        key=identity(r)
        self.f['support']=[dict(r,key=key,quote='复测结果。')]
        d=dict(self.base,op='article-originals')
        items=Research.handle(self.owner,d)['items']
        self.assertEqual(items[0]['author'],'样本作者')
        self.assertNotIn('body',items[0])
        d.update(docId=key)
        self.assertEqual(Research.handle(self.owner,d)['original']['body'],r['body'])
        self.f['support'][0]['kind']='snippet'
        with self.assertRaises(ValueError):Research.handle(self.owner,d)
        self.f['support'][0]['kind']='article'
        self.j['cfg']['sites']=[]
        with self.assertRaises(ValueError):Research.handle(self.owner,d)
        self.connect.assert_not_called()

    def test_uses_editor_per_study_service_no_auto_budget(self):
        p=self.preview()
        self.connect.assert_not_called()
        self.assertFalse(p['gap'])
        d=self.send(p)['draft']
        self.assertEqual(d['sections'],self.paper['sections'])
        self.assertEqual(len(d['references']),2)
        self.assertEqual(self.ask.call_args.kwargs['target']['team'],'editor')
        self.assertEqual(model.budget(50)['used'],0)
        self.assertEqual(model.budget(50)['roamUsed'],0)
        self.assertEqual(self.j['status'],'paused')
        self.assertNotIn('example.invalid',str(self.ask.call_args.args[2]))
        self.assertEqual(self.ask.call_count,1)

    def test_unauthorized_or_insufficient_data_no_dispatch(self):
        p=self.preview()
        for kwargs in (dict(confirm=False),dict(block=True),dict(revision='stale')):
            with self.assertRaises(ValueError):self.send(p,**kwargs)
        self.f['support'][-1]['url']='https://example.invalid/tree'
        current=self.preview()
        self.assertTrue(current['gap'])
        with self.assertRaises(ValueError):self.send(current)
        self.f['support'][-1]['source']='qq'
        self.assertEqual(self.preview()['sources'],[])
        self.connect.assert_not_called()

    def test_no_unknown_refs_or_unsupported_claims(self):
        p=self.preview()
        self.paper['sections'][0]['refs']=[999]
        with self.assertRaisesRegex(ValueError,'原文'):self.send(p)
        self.ask.return_value=({'gap':'缺少复测条件'}, {})
        with self.assertRaisesRegex(ValueError,'缺少复测条件'):self.send(p)
        self.f['life']={'expires':1}
        self.assertEqual(self.preview()['sources'],[])
        with self.assertRaisesRegex(ValueError,'已变化'):self.send(p)

    def test_counterevidence_and_revocation(self):
        f=deepcopy(self.f);f.update(id='conflict',state='存在分歧',against=[f['support'].pop()])
        self.j['findings'].append(f)
        p=self.preview()
        with self.assertRaisesRegex(ValueError,'遗漏'):self.send(p)
        self.paper['sections'].append(dict(heading='相反记录',type='分歧',refs=[3,4],text='两个来源仍需对照。'))
        self.assertEqual(len(self.send(p)['draft']['sections']),4)
        def revoked(*args,**kwargs):
            self.j['cfg']['sites']=[]
            return self.paper,{}
        self.ask.side_effect=revoked
        with self.assertRaisesRegex(ValueError,'写作期间'):self.send(p)

    @unittest.skipUnless(sync_playwright and os.name=='nt','Requires local Edge')
    def test_manual_preview_edit_and_archive(self):
        with patch.object(build,'snapshot',return_value=[]),sync_playwright() as pw:
            html=build.html().replace('<html lang=','<html data-model-settings="1" lang=').replace(
                'normalize();render();threadOpening();runTracker();connectLive();',
                """normalize();db.permissions.research='ask';db.permissions.semantic='ask';page='essays';
                runs.set('forest',window.study);render();window.snap=()=>parsePortable(JSON.stringify(db)).books;""")
            browser=pw.chromium.launch(channel='msedge',headless=True,args=['--disable-background-networking'])
            try:
                page=browser.new_page(viewport={'width':850,'height':770})
                errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
                page.set_default_timeout(3500)
                base='http://127.0.0.1:18881/'
                def intercept(route):
                    req=route.request
                    if req.url==base:return route.fulfill(status=200,content_type='text/html; charset=utf-8',body=html)
                    if req.url==base+'agent-config':return route.fulfill(status=200,json=profiles.command(req.post_data_json))
                    if req.url==base+'research' and req.post_data_json.get('op','').startswith('article-'):
                        return route.fulfill(status=200,json=Research.handle(self.owner,req.post_data_json))
                    route.abort()
                page.route('**/*',intercept)
                page.add_init_script('window.study='+json.dumps(Research.snapshot(None,self.j)))
                page.goto(base)
                self.assertFalse(errors,errors)
                page.click('[data-a=article-start]')
                page.click('[data-a=article-start][data-id=forest]')
                page.wait_for_selector('#long-model')
                self.ask.assert_not_called()
                page.select_option('#long-model',index=1)
                page.click('[data-a=article-send]')
                page.wait_for_selector('[data-a=article-keep]')
                self.assertEqual(self.ask.call_args.kwargs['target']['model'],profiles.initial()['providers'][0]['models'][1])
                self.assertFalse(page.evaluate('window.snap()||[]'))
                page.click('[data-a=article-keep]')
                # Draft and saved article share a heading. Wait for the saved view, after stamp validation.
                page.wait_for_selector('[data-a=article-keep]',state='detached')
                page.wait_for_selector('.long-page header small:has-text("收录")')
                self.assertTrue(page.evaluate('window.snap()[0].sections.length===3'))
                page.click('.long-source summary >> nth=0')
                self.assertIn('复核林冠高度',page.inner_text('.long-page'))
                page.click('[data-a=close]')
                page.keyboard.press('Control+k')
                page.fill('#search-field','测量间隔')
                page.wait_for_selector('#local-hits [data-a=qx-book]')
                self.assertFalse(errors,errors)
            finally:browser.close()

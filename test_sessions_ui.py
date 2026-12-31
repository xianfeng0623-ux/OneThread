"""Offline Edge with a real isolated SQLite job and in-process team commands."""
import os
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import build
from research_api import Research
from test_collaboration import seed
from frontier import Frontier
import model_bridge as model
from test_conversations_ui import sync_playwright


@unittest.skipUnless(sync_playwright and os.name=='nt','Needs local Edge')
class SessionUI(unittest.TestCase):
    def test_team_controls(self):
        with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw, \
                patch.object(build,'snapshot',return_value=[]), \
                patch.object(model,'LEDGER',Path(tmp)/'usage.sqlite'), \
                patch.object(model,'run',return_value={'value':{'report':'用现场观测记录核查树高','_team':{'remember':'比较仪器量程前先核对单位'}}}):
            e=Frontier(Path(tmp))
            browser=pw.chromium.launch(channel='msedge',headless=True,args=['--disable-background-networking'])
            try:
                e.set_interest('生态研究')
                j=seed(e)
                t=e.team.enqueue(j,'user','mine','核查树高测量仪的精度')
                other=e.team.enqueue(j,'user','audit','检查林间距的适用条件')
                e.launch('river','河道调查',dict(ai=True,sites=['bilibili','zhihu']),False)
                html=build.html().replace('<html lang=', '<html data-team="1" lang=')
                html=html.replace('normalize();render();threadOpening();runTracker();connectLive();',
                  "normalize();render();runs.set('forest',window.jobSnapshot);ui.team('forest');")
                page=browser.new_page(viewport={'width':980,'height':730})
                errors=[]
                page.on('pageerror',lambda ex:errors.append(str(ex)))
                page.set_default_timeout(3800)
                def intercept(route):
                    req=route.request
                    if req.url=='http://127.0.0.1:18881/':
                        return route.fulfill(status=200,content_type='text/html; charset=utf-8',body=html)
                    if req.url=='http://127.0.0.1:18881/research' and req.method=='POST':
                        data=req.post_data_json
                        if data.get('op','').startswith('team'):
                            with e.lock:answer=e.team.command(data)
                            return route.fulfill(status=200,json=answer)
                    route.abort()
                page.route('**/*',intercept)
                page.add_init_script('window.jobSnapshot='+json.dumps(Research.snapshot(None,j)))
                page.goto('http://127.0.0.1:18881/')
                page.wait_for_function("()=>document.querySelector('[data-a=crew-tab]')||document.querySelector('#crew-note')?.textContent")
                self.assertFalse(errors,errors)
                self.assertTrue(page.locator('[data-a=crew-tab]').count(),page.inner_text('body')[-520:])
                def click(act,id=''):
                    page.click('[data-a="'+act+'"]'+('[data-id="'+id+'"]' if id else ''))
                click('crew-tab','任务')
                click('crew-filter','investigator')
                self.assertEqual(page.locator('.session-row').count(),1)
                click('crew-pause',t['id'])
                page.wait_for_selector('.session-row[data-status=paused]')
                self.assertEqual(t['status'],'paused')
                self.assertEqual(other['status'],'ready')
                click('crew-resume',t['id'])
                page.wait_for_selector('.session-row[data-status=ready]')
                self.assertEqual(t['status'],'ready')
                e.team.prepare(j,t)
                e.team.execute(j,t)
                click('crew-refresh')
                click('crew-follow',t['id'])
                page.fill('#crew-assign textarea','查一下不同坡度带来的误差')
                page.click('#crew-assign button[type=submit]')
                page.wait_for_selector('.session-row[data-status=ready]')
                active=j['team']['tasks'][-1]
                self.assertEqual(active['session'],t['session'])
                self.assertEqual(active['turn'],2)
                click('crew-assign')
                self.assertEqual(page.locator('#crew-assign optgroup').count(),5)
                page.select_option('#crew-assign select','guide_report')
                page.fill('#crew-assign textarea','解释树高测量有哪些局限')
                page.click('#crew-assign button[type=submit]')
                page.wait_for_selector('.crew-filters')
                click('crew-filter','guide')
                self.assertIn('解释树高测量',page.inner_text('.session-row'))
                click('crew-tab','角色记忆')
                page.select_option('#crew-role','mine')
                dialogs=[]
                def allow(d):
                    dialogs.append(d.message);d.accept()
                page.on('dialog',allow)
                click('crew-reuse')
                page.wait_for_selector('button:has-text("撤销复用")')
                self.assertIn('比较仪器量程前先核对单位',dialogs[0])
                self.assertIn('调查员',dialogs[0])
                self.assertIn('仅「河道调查」',dialogs[0])
                self.assertIn('reuse',j['team']['roles']['mine']['memory'][0])
                click('crew-reuse')
                page.wait_for_selector('button:has-text("允许同角色跨课题复用")')
                self.assertNotIn('reuse',j['team']['roles']['mine']['memory'][0])
                page.select_option('[data-recipient]','')
                click('crew-reuse')
                page.wait_for_selector('button:has-text("撤销复用")')
                self.assertIn('以后所有获准课题',dialogs[-1])
                page.fill('#crew-pin textarea','保存这行草稿')
                click('crew-grants')
                page.wait_for_selector('.qx-memory-grant article')
                self.assertIn('比较仪器量程前先核对单位',page.inner_text('.qx-memory-grant'))
                page.click('.qx-memory-grant article button')
                page.wait_for_selector('.qx-memory-grant article',state='detached')
                self.assertIn('没有跨课题',page.inner_text('.qx-memory-grant'))
                page.click('.qx-memory-grant .buttons button')
                page.wait_for_selector('button:has-text("允许同角色跨课题复用")')
                self.assertEqual(page.input_value('#crew-pin textarea'),'保存这行草稿')
                page.set_viewport_size({'width':410,'height':760})
                self.assertTrue(page.evaluate("()=>{let e=document.querySelector('#crew-panel');return e.scrollWidth<=e.clientWidth+1}"))
                self.assertEqual(errors,[])
            finally:
                browser.close()
                e.close()

    def test_archive_review_and_return(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw, \
                patch.object(build,'snapshot',return_value=[]), \
                patch.object(model,'LEDGER',Path(tmp)/'usage.sqlite'), \
                patch.object(model,'run',side_effect=AssertionError('No model calls')):
            e=Frontier(Path(tmp))
            browser=pw.chromium.launch(channel='msedge',headless=True,args=['--disable-background-networking'])
            try:
                e.set_interest('生态研究')
                j=seed(e)
                j.update(status='paused',track=True)
                f=j['findings'][0]
                f.update(domain='自然',group='树木',at=1700000000,why='依据')
                e.save(j)
                html=build.html().replace('normalize();render();threadOpening();runTracker();connectLive();',
                    "normalize();applyJob(window.jobSnapshot);background={resident:true};render();liveEvidence(byId.onlinefact);")
                page=browser.new_page(viewport={'width':1000,'height':780})
                errors=[]
                page.on('pageerror',lambda exc:errors.append(str(exc)))
                page.set_default_timeout(3400)
                from taxonomy import Atlas
                atlas=Atlas(e,lambda:[])
                from desktop_conditions import Windows
                app=SimpleNamespace(engine=e,closing=False,leases={},windows=Windows(),resident=False,atlas=atlas)
                def intercept(route):
                    req=route.request
                    if req.url=='http://127.0.0.1:18881/':
                        return route.fulfill(status=200,content_type='text/html; charset=utf-8',body=html)
                    if req.url=='http://127.0.0.1:18881/research' and req.method=='POST':
                        data=req.post_data_json
                        if data['op']=='atlas-suggest':
                            return route.fulfill(status=200,json=Research.handle(app,data))
                        if data['op']=='atlas-correct':
                            atlas.correct(data)
                            return route.fulfill(status=200,json=dict(atlas=atlas.state()))
                        if data['op']=='review':
                            Research.decide(app,j,data)
                            e.save(j)
                            return route.fulfill(status=200,json=dict(ids=['forest'],jobs=[Research.snapshot(None,j)],
                                                   sites={},cfg={},used=0,budget={},runtime={}))
                        if data['op']=='fact-history':
                            return route.fulfill(status=200,json=Research.handle(app,data))
                    route.abort()
                page.route('**/*',intercept)
                page.add_init_script('window.jobSnapshot='+json.dumps(Research.snapshot(None,j)))
                page.goto('http://127.0.0.1:18881/')
                self.assertFalse(errors)
                page.click('[data-a=atlas-correct]')
                page.fill('#atlas-path','森林 › 植被变化')
                page.click('[data-a=atlas-check]')
                self.assertEqual(atlas.state()['pins'],[])
                page.click('[data-a=atlas-confirm]')
                page.wait_for_selector('[data-a=atlas-confirm]',state='hidden')
                self.assertEqual(atlas.state()['pins'],[f['name']])
                self.assertEqual(f['domain'],'自然')
                page.reload()
                page.click('details.fact-life summary')
                page.click('[data-a=fact-clock]')
                page.fill('#fact-clock input[name=reviewAt]','2025-01-01T11:30')
                page.click('#fact-clock button[type=submit]')
                page.wait_for_selector('[data-a=fact-journal]')
                self.assertIn('时效待查',page.inner_text('details.fact-life'))
                self.assertEqual(j['status'],'paused')
                self.assertTrue(j['track'])
                page.click('[data-a=fact-journal]')
                page.wait_for_selector('section.fact-life')
                self.assertIn('调整适用期与复查安排',page.inner_text('section.fact-life'))
                page.click('#dialog [data-a=back]')
                self.assertIn('11:30',page.inner_text('details.fact-life'))
                self.assertFalse(errors)
            finally:
                browser.close()
                e.close()

    def test_roam_budget_and_record(self):
        from types import SimpleNamespace
        from channels import Channels
        from test_roam_handoff import example
        with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw, \
                patch.object(build,'snapshot',return_value=[]), \
                patch.object(model,'LEDGER',Path(tmp)/'usage.sqlite'), \
                patch.object(model,'run',side_effect=AssertionError('Offline only')):
            e=Frontier(Path(tmp))
            browser=pw.chromium.launch(channel='msedge',headless=True,args=['--disable-background-networking'])
            try:
                c=Channels(SimpleNamespace(engine=e,paused=False,alive=lambda:True))
                e.prefs={'limit':50,'ai':True,'sites':['bilibili']}
                c.allowed=True
                c.save([dict(example(),pending=False,review=dict(reason='已有相同材料',decision='defer',
                         at=1234567890,looked=[],passages=[dict(kind='评论',ref='5',text='测量误差不可忽视')],access='已补读'))])
                html=build.html().replace('normalize();render();threadOpening();runTracker();connectLive();',
                   "normalize();threadData=window.roamFixture;window.openEvent=ui['qx-event'];page='journey';render();ui['qx-config']();")
                page=browser.new_page(viewport={'width':560,'height':760})
                errors=[]
                page.on('pageerror',lambda exc:errors.append(str(exc)))
                page.set_default_timeout(3600)
                def intercept(route):
                    req=route.request
                    if req.url=='http://127.0.0.1:18881/':
                        return route.fulfill(status=200,content_type='text/html; charset=utf-8',body=html)
                    if req.url=='http://127.0.0.1:18881/research' and req.method=='POST':
                        d=req.post_data_json
                        if d.get('op')=='channel-config':
                            c.command(d)
                            return route.fulfill(status=200,json=dict(channels=c.view(model.budget(50))))
                    route.abort()
                page.route('**/*',intercept)
                page.add_init_script('window.roamFixture='+json.dumps(c.view(model.budget(50))))
                page.goto('http://127.0.0.1:18881/')
                page.fill('#qx-studyCap','9')
                page.fill('#qx-roamParallel','2')
                page.fill('#qx-unknown','7')
                page.check('#qx-bili')
                page.check('#qx-hn')
                for site in ['stack','rust','arduino','julia','discourse']:
                    self.assertFalse(page.is_checked('#qx-'+site))
                page.check('#qx-rust')
                page.click('[data-a=qx-config-save]')
                page.wait_for_selector('[data-a=qx-config-save]',state='hidden')
                self.assertEqual(c.cfg['studyCap'],9)
                self.assertIn('rust',c.cfg['sources'])
                self.assertEqual(c.cfg['roamParallel'],2)
                self.assertEqual(c.cfg['weights']['unknown'],7)
                page.click('[data-a=roam-action][data-id^="hn|"][data-id$="|pause"]')
                page.wait_for_selector('[data-a=roam-action][data-id^="hn|"][data-id$="|resume"]')
                self.assertEqual(c.state['workers']['hn']['status'],'paused')
                self.assertEqual(c.state['workers']['bili']['status'],'idle')
                page.click('[data-a=roam-action][data-id^="hn|"][data-id$="|resume"]')
                page.wait_for_selector('[data-a=roam-action][data-id^="hn|"][data-id$="|pause"]')
                self.assertEqual(c.state['workers']['hn']['status'],'idle')
                self.assertTrue(page.evaluate("Array.from(document.querySelectorAll('.session-row')).every(x=>x.scrollWidth<=x.clientWidth+1)"))
                page.evaluate("openEvent('event0')")
                self.assertIn('暂缓立题',page.inner_text('#dialog'))
                page.click('#dialog details summary')
                self.assertIn('测量误差不可忽视',page.inner_text('#dialog'))
                page.click('[data-a=qx-handoff]')
                page.wait_for_selector('[data-a=qx-handoff]',state='hidden')
                self.assertTrue(c.record('event0')['manual'])
                self.assertFalse(errors)
            finally:
                browser.close()
                e.close()

    def test_old_backup_retains_local_forget_and_permissions(self):
        with sync_playwright() as pw,patch.object(build,'snapshot',return_value=[]):
            browser=pw.chromium.launch(channel='msedge',headless=True,args=['--disable-background-networking'])
            try:
                html=build.html().replace('normalize();render();threadOpening();runTracker();connectLive();',"""
                normalize();render();
                window.retirementCase=()=>{
                    db.memories=[];db.forgotten=[];db.chats=[{localId:'old',text:'曾经使用某种记录软件',user:true},
                    {localId:'reply',inReplyTo:'old',text:'收到'}];
                    rememberFact('软件偏好','主动告知',null,'','old');
                    rememberFact('预算三百','手工编辑');
                    rememberFact('停用信息','手工编辑');
                    const [stop,edit,remove]=db.memories;
                    const old=JSON.stringify(db);
                    rememberFact('预算两百','手工编辑',edit.id);
                    ui['memory-ok'](remove.id);
                    stop.disabled=true;
                    db.permissions.personal='no';
                    previewPortable(old,'较早的个人备份');
                    const s=pendingImport.state;
                    return [s.memories.map(m=>[m.text,!!m.disabled]),s.permissions.personal,
                            s.chats.filter(m=>m.excludeFromContext).length,
                            memoryHistory(s.chats,[]).length, s.forgotten.includes('removed:'+remove.id)]
                };
                """)
                page=browser.new_page()
                page.route('**/*',lambda r:r.fulfill(status=200,content_type='text/html; charset=utf-8',body=html)
                    if r.request.url=='http://127.0.0.1:18881/' else r.abort())
                page.goto('http://127.0.0.1:18881/')
                self.assertEqual(page.evaluate("retirementCase()"),[[['停用信息',True],['预算两百',False]],'no',2,0,True])
                self.assertIn('跳过已删除记忆 1 条',page.inner_text('#dialog'))
            finally:browser.close()

    def test_price_draft_saves_without_sending(self):
        import agent_models
        with tempfile.TemporaryDirectory() as tmp,sync_playwright() as pw, \
                patch.object(build,'snapshot',return_value=[]), \
                patch.object(model,'LEDGER',Path(tmp)/'usage.sqlite'), \
                patch.object(agent_models,'FILE',Path(tmp)/'agent.json'), \
                patch.object(agent_models,'LEGACY',Path(tmp)/'missing'), \
                patch.object(model,'run',side_effect=AssertionError('No model calls')):
            browser=pw.chromium.launch(channel='msedge',headless=True,args=['--disable-background-networking'])
            try:
                html=build.html().replace('<html lang=', '<html data-model-settings="1" data-team="1" lang=')
                html=html.replace('normalize();render();threadOpening();runTracker();connectLive();',
                      "normalize();rememberAgent(window.conf);prefSection='models';navigate('settings',true);")
                page=browser.new_page(viewport={'width':960,'height':760})
                errors=[]
                page.on('pageerror',lambda exc:errors.append(str(exc)))
                page.set_default_timeout(3200)
                def intercept(route):
                    req=route.request
                    if req.url=='http://127.0.0.1:18881/':
                        return route.fulfill(status=200,content_type='text/html; charset=utf-8',body=html)
                    if req.url=='http://127.0.0.1:18881/agent-config':
                        d=req.post_data_json
                        return route.fulfill(status=200,json=model.service_today() if d['op']=='usage' else agent_models.command(d))
                    route.abort()
                page.route('**/*',intercept)
                conf=agent_models.command(dict(op='get'))
                page.add_init_script('window.conf='+json.dumps(conf))
                page.goto('http://127.0.0.1:18881/')
                page.click('[data-a=model-rates]')
                page.fill('#model-rates input[name=input0]','1.625')
                page.fill('#model-rates input[name=output0]','5')
                page.click('#model-rates button')
                page.click('[data-a=model-limit][data-id=default]')
                page.fill('#model-cap input[name=money]','12.50')
                page.fill('#model-cap input[name=studyMoney]','2')
                page.click('#model-cap button')
                with page.expect_response('**/agent-config'):page.click('[data-a=save-agents]')
                config=agent_models.command(dict(op='get'))
                p=config['providers'][0]
                self.assertEqual(p['rates'][p['models'][0]],{'input':1625,'output':5000})
                self.assertEqual(config['limits']['default'],{'money':1250,'studyMoney':200})
                self.assertFalse(model.LEDGER.exists())
                page.click('[data-a=model-log]')
                page.get_by_text('今天尚无新记录。').wait_for()
                self.assertFalse(errors,errors)
            finally:browser.close()

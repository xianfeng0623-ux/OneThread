"""Run the bundled composer with fake data. No service, external model or user profile."""
import os
import io
import zipfile
import base64
import workbook
import unittest
from unittest.mock import patch

import build
from test_conversations_ui import sync_playwright

START='normalize();render();threadOpening();runTracker();connectLive();'
FIXTURE="""
normalize();
db.permissions.chat='auto';db.permissions.personal='auto';db.reviewMemory=false;
db.minds=['南坡','北坡'].map((name,i)=>({id:'m'+i,name,at:10,journal:[],ignored:[],status:'已暂停',
 nodes:[{id:'root',title:name,parent:'',proof:[]},{id:'n',title:'灌溉方案',parent:'root',proof:[evidence[i].id],desc:name+'水量'}]}));
const fixture={id:'field',topic:'旱地调查',auto:true,cfg:{sites:['bilibili']},rev:4,status:'paused',history:[],findings:[],routes:[
 {id:'sub',label:'年降雨量',status:'ready',scope:'map',hint:'核对分布',q:'年雨量',ref:{source:'bilibili',quote:'雨量不足'}},
 {id:'qq',label:'禁止外发',status:'ready',ref:{source:'qq',quote:'private'}}]};
runs.set('field',fixture);controlState={ids:['field'],updated:100};
window.pins={toolGrantSettings,chatToolGrants,placeAtlas,db,fixture,ui,autoProfile,urgentInsert,alertStale,profileEditor,objectKey,resolveObject,objectList,pinObjects,space,openSpace,evidence};
window.actions=[];
live=async(op,params)=>{
 if(op==='sync')return {jobs:[]};
 window.actions.push([op,params]);
 if(op==='branch-control'){
  Object.assign(fixture.routes[0],{status:'held',userHold:'ready'});fixture.rev++;
  return {jobs:[fixture]}
 }
};
render();chatWindow();
"""

@unittest.skipUnless(sync_playwright and os.name=='nt','Requires Edge')
class ChatObjects(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw=sync_playwright().start()
        cls.browser=cls.pw.chromium.launch(channel='msedge',headless=True,args=['--disable-background-networking'])
        notes=[dict(engine='fixture',name=name,claim='原文'+name,body='测试',kind='字幕',url='',time=i,question='依据',ask='',domain=name,topic=name)
               for i,name in enumerate(['水源','河道','土壤'])]
        video=dict(bv='BV0000000000',title='样本',author='样本',lane='test',at=1,notes=notes,
                   duration=90,sub=1,asr=0,comments=0,parts=1,speech='',text=[])
        with patch.object(build,'snapshot',return_value=[video]):
            cls.html=build.html().replace(START,FIXTURE)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close();cls.pw.stop()

    def setUp(self):
        self.page=p=self.browser.new_page(viewport={'width':1120,'height':820})
        self.addCleanup(p.close)
        self.calls=[];self.errors=[];self.schedules=[]
        p.set_default_timeout(3000)
        p.on('pageerror',lambda e:self.errors.append(str(e)))
        def intercept(route):
            req=route.request
            if req.url=='http://127.0.0.1:18881/':
                return route.fulfill(content_type='text/html; charset=utf-8',body=self.html)
            if req.url=='http://127.0.0.1:18881/tray-reminders':
                data=req.post_data_json
                self.schedules.append(data)
                return route.fulfill(json={'active':True,'items':{n['token']:{'sent':None} for n in data['items']}})
            if req.url=='http://127.0.0.1:18881/model':
                self.calls.append(req.post_data_json['data'])
                return route.fulfill(json={'value':{'answer':'模拟回答','refs':[]}})
            if req.url=='http://127.0.0.1:18881/research' and req.post_data_json.get('op')=='workbook':
                return route.fulfill(json=workbook.export(req.post_data_json['rows']))
            route.abort()
        p.route('**/*',intercept)
        p.goto('http://127.0.0.1:18881/')
        self.assertFalse(self.errors)

    def tearDown(self):
        self.assertFalse(self.errors)

    def send(self,text):
        p=self.page
        p.fill('#speak textarea',text)
        p.click('#speak button[type=submit]')
        p.wait_for_selector('.chat-wait',state='detached')
        self.assertFalse(self.errors)
        return p.locator('#conversation .bubble').last.inner_text()

    def test_memory_conflict_uses_local_recall_and_honors_choice(self):
        p=self.page
        recalled=[]
        def recall(route):
            recalled.append(route.request.post_data_json)
            route.fulfill(json=dict(engine='Mem0 · 本地 BGE',matches=[[0,.74]]))
        p.route('**/memory-recall',recall)
        p.evaluate("""()=>{
          pins.db.memories=[{id:'other',room:'another',text:'只有其他会话知道的安排'},
            {id:'b',text:'每月书费 120 元',category:'预算',version:3,origin:'old',at:100,source:'主动告知'}];
          pins.db.reminders=[{id:'r',memoryId:'b',memoryVersion:3,label:'旧提醒'}]
        }""")
        def propose():
            p.fill('#speak textarea','记住 我每月书费 300 元')
            p.click('#speak button[type=submit]')
            p.wait_for_selector('.qx-memory-grant')
        propose()
        self.assertEqual(recalled[0]['rows'],['每月书费 120 元'])
        self.assertIn('整个知识空间',p.inner_text('.qx-memory-grant'))
        self.assertIn('1 条关联提醒',p.inner_text('.qx-memory-grant'))
        p.keyboard.press('Escape')
        p.wait_for_selector('.chat-wait',state='detached')
        self.assertEqual(p.evaluate("pins.db.memories[1].version"),3)
        propose()
        p.check('.qx-memory-grant input[value="0"]')
        p.click('.qx-memory-grant [value=apply]')
        p.wait_for_selector('.chat-wait',state='detached')
        self.assertEqual(p.evaluate("""()=>{
          const m=pins.db.memories[1];return [m.version,m.text,m.room,m.category,pins.db.forgotten.includes('origin:old'),
            pins.alertStale(pins.db.reminders[0])]
        }"""),[4,'我每月书费 300 元','','预算',True,True])
        self.assertFalse(self.calls)

    def test_memory_rejects_stale_replacement_and_allows_separate(self):
        p=self.page
        p.evaluate("pins.db.useMem0=false")
        self.assertIn('已保存',self.send('记住 我的月度预算 800 元'))
        for replace in (True,False):
            p.fill('#speak textarea','记住 我的月度预算 600 元')
            p.click('#speak button[type=submit]')
            p.wait_for_selector('.qx-memory-grant')
            if replace:
                p.check('.qx-memory-grant input[value="0"]')
                p.evaluate("pins.db.memories[0].version+=1")
            p.click('.qx-memory-grant [value=apply]')
            p.wait_for_selector('.chat-wait',state='detached')
            self.assertEqual(p.evaluate('pins.db.memories.length'),1 if replace else 2)
        self.assertEqual(p.evaluate("pins.db.memories[1].text"),'我的月度预算 800 元')
        self.assertFalse(self.calls)

    def test_memory_receipt_survives_tool_reply(self):
        p=self.page
        p.evaluate("""()=>{
          document.documentElement.dataset.workspaceAgent='1';
          pins.db.memories=[{id:'one',room:'general',text:'给水管材料预算',version:1}]
        }""")
        p.route('**/memory-recall',lambda r:r.fulfill(json=dict(engine='Mem0 · 本地 BGE',matches=[[0,.72]])))
        def tool(route):
            self.calls.append(route.request.post_data_json['data'])
            route.fulfill(json={'value':{'answer':'请核对','refs':[],'tool':{'action':'draft_note','desc':'模拟草稿'}}})
        p.route('**/model',tool)
        self.assertIn('笔记草稿',self.send('整理管道造价的笔记'))
        self.assertEqual(p.evaluate('pins.db.chats.at(-1).memoryUse.matches'),['semantic'])
        p.click('.analysis-note summary')
        self.assertIn('本机语义匹配',p.inner_text('.analysis-note'))
        p.evaluate("pins.db.memories[0].disabled=true")
        self.send('然后呢')
        self.assertNotIn('笔记草稿',str(self.calls[-1]['recent']))

    def test_no_replay_of_declined_memory_command(self):
        p=self.page
        p.evaluate("pins.db.permissions.memory='no'")
        self.assertIn('没有写入',self.send('记住 我的陶瓷爱好'))
        self.assertFalse(self.calls)
        self.send('记住 密钥是 fake-test-only')
        self.assertFalse(p.evaluate("JSON.stringify(pins.db.chats).includes('fake-test-only')"))
        self.send('说说河流')
        self.assertEqual(len(self.calls),1)
        self.assertNotIn('陶瓷',str(self.calls[0]))

    def test_compare_and_room(self):
        p=self.page
        p.click('[data-a=object-picker]')
        p.fill('#qx-object-query','灌溉方案')
        options=p.locator('#qx-choice button')
        self.assertEqual(options.count(),2)
        options.first.click()
        options.last.click()
        p.click('#qx-picker [data-a=object-picker]')
        p.click('[data-a=chat-create]')
        self.assertEqual(p.locator('#qx-objects .qx-object').count(),0)
        p.select_option('#chat-room','general')
        self.assertEqual(p.locator('#qx-objects .qx-object').count(),2)
        p.click('[data-a=object-compare]')
        self.assertIn('比较',p.input_value('#speak textarea'))
        self.assertIn('模拟回答',self.send('现在是什么情况'))
        d=self.calls[-1]
        self.assertEqual([v['origin'] for v in d['selectedObjects']],['南坡','北坡'])
        self.assertEqual([v['name'] for v in d['sources']],['水源','河道'])
        self.assertEqual(p.locator('#qx-objects .qx-object').count(),0)
        self.assertEqual(p.locator('#conversation .qx-object').count(),2)
        with p.expect_download() as exported:
            p.click('[data-a=object-book]')
        with zipfile.ZipFile(exported.value.path()) as z:
            sheet=z.read('xl/worksheets/sheet1.xml').decode('utf8')
        for value in ('南坡水量','北坡水量','原文水源','模拟回答'):
            self.assertIn(value,sheet)
        self.assertIn('已回读',p.inner_text('#conversation'))
        p.locator('#conversation [data-a=object-view]').first.click()
        self.assertIn('南坡水量',p.inner_text('#dialog'))
        p.click('[data-a=object-reuse]')
        self.assertEqual(p.locator('#qx-objects .qx-object').count(),1)
        p.click('#qx-objects [data-a=object-remove]')
        self.assertEqual(p.locator('#qx-objects .qx-object').count(),0)

    def test_recheck_and_personal(self):
        p=self.page
        p.evaluate("pins.pinObjects([pins.objectKey('node','m0','n')]); pins.db.permissions.personal='no'")
        self.assertIn('未授权',self.send('分析它'))
        p.evaluate("pins.db.permissions.personal='auto';pins.db.minds[0].nodes[1].title='新名字'")
        self.assertIn('已经更新',self.send('分析它'))
        self.assertFalse(self.calls)
        self.assertTrue(p.evaluate("!pins.resolveObject(pins.objectKey('lead','field','qq'),'general')"))
        self.assertTrue(p.evaluate("!pins.resolveObject(pins.objectKey('node','m0','n'),'m1')"))

    def test_lead_target_and_pause(self):
        p=self.page
        p.evaluate("pins.ui['qx-route-ask']('field|sub')")
        self.assertIn('年降雨量',self.send('它现在什么情况？'))
        self.assertFalse(self.calls)
        p.evaluate("pins.ui['qx-route-ask']('field|sub')")
        self.send('为什么优先查它')
        self.assertEqual(self.calls[0]['selectedObjects'][0]['quote'],'雨量不足')
        p.evaluate("pins.ui['qx-route-ask']('field|sub')")
        p.once('dialog',lambda d:d.accept())
        self.assertIn('所属课题仍暂停',self.send('暂停这条线索'))
        self.assertEqual(p.evaluate('actions[0][1].route'),'sub')
        self.assertEqual(p.evaluate('actions[0][1].expectedRev'),4)
        self.assertEqual(len(self.calls),1)

    def test_revoked_source_does_not_return_in_followup(self):
        p=self.page
        p.evaluate("pins.ui['qx-route-ask']('field|sub')")
        self.send('这个数据从哪来')
        p.evaluate("pins.fixture.cfg.sites=[]")
        self.send('解释你之前的说法')
        self.assertEqual(len(self.calls),2)
        self.assertFalse(self.calls[-1]['recent'])
        self.assertNotIn('雨量不足',str(self.calls[-1]))

    def test_change_while_consent_open(self):
        p=self.page
        p.evaluate("pins.pinObjects([pins.objectKey('node','m0','n')]);pins.db.permissions.personal='ask'")
        p.fill('#speak textarea','分析比较')
        p.click('#speak button[type=submit]')
        p.wait_for_selector('.qx-memory-grant')
        p.evaluate("pins.db.minds[0].nodes[1].desc='刚更新的说明'")
        p.click('.qx-memory-grant [value=grant]')
        p.wait_for_selector('.chat-wait',state='detached')
        self.assertIn('已经更新',p.inner_text('#conversation'))
        self.assertFalse(self.calls)

    def test_profile_categories_and_discarded_origin(self):
        p=self.page
        result=p.evaluate("""()=>{
          const q='我用的是示例会员',candidate={text:q,quote:'示例会员',category:'订阅权益',basis:'用户自述'};
          pins.ui['mem-category']('订阅权益');
          pins.autoProfile(candidate,q,'general','msg');
          pins.ui['mem-category']('订阅权益');
          pins.autoProfile({...candidate,quote:'未出现的文字'},q,'general','msg');
          const initial=pins.db.memories.length;
          pins.autoProfile(candidate,q,'general','msg');
          const m=pins.db.memories[0];
          pins.ui['memory-ok'](m.id);
          pins.autoProfile({...candidate,text:'我用的是改写后的会员'},q,'general','msg');
          return [initial,m.category,m.basis,m.origin,m.level,pins.db.memories.length]
        }""")
        self.assertEqual(result,[0,'订阅权益','用户自述','msg','未指定',0])

    def test_linked_reminder_survives_as_independent_or_is_removed(self):
        p=self.page
        for mode in ('unlink','remove-all'):
            p.evaluate("pins.ui['memory-new']()")
            p.fill('[name=text]','已开通示例服务 '+mode)
            p.select_option('[name=category]','订阅权益')
            p.click('#memory-form .primary')
            p.evaluate("pins.profileEditor(pins.db.memories[0].id)")
            p.click('[data-a=mem-alert]')
            self.assertEqual(p.input_value('[name=alertTime]'),'')
            p.fill('[name=alertTime]','2021-01-15T14:06')
            p.fill('[name=alertTitle]','复查权益 '+mode)
            p.fill('[name=alertFrom]','自设日期')
            p.click('[data-a=qx-alert-save]')
            self.assertIn('复查权益 '+mode,p.evaluate("pins.urgentInsert()"))
            p.evaluate("pins.profileEditor(pins.db.memories[0].id)")
            p.fill('[name=text]','服务已到期 '+mode)
            p.click('#memory-form .primary')
            self.assertNotIn('复查权益 '+mode,p.evaluate("pins.urgentInsert()"))
            p.evaluate("pins.ui['memory-drop'](pins.db.memories[0].id)")
            p.click('[data-a=mem-'+mode+']')
            self.assertEqual(p.evaluate("pins.db.memories.length"),0)
        self.assertEqual(p.evaluate("pins.db.reminders.map(n=>[n.label,!!n.memoryId])"),[['复查权益 unlink',False]])

    def test_resident_alert_revoked_on_memory_edit(self):
        p=self.page
        p.evaluate("pins.ui['memory-new']()")
        p.fill('[name=text]','私人会员')
        p.click('#memory-form .primary')
        p.evaluate("pins.profileEditor(pins.db.memories[0].id)")
        p.click('[data-a=mem-alert]')
        self.assertFalse(p.is_checked('#qx-tray'))
        p.fill('[name=alertTime]','2031-01-15T14:06')
        p.fill('[name=alertTitle]','私人提醒')
        p.fill('[name=alertFrom]','私人依据')
        p.check('#qx-notify')
        p.check('#qx-tray')
        self.assertFalse(p.is_checked('#qx-notify'))
        with p.expect_response('**/tray-reminders'):
            p.click('[data-a=qx-alert-save]')
        data=self.schedules[-1]
        self.assertEqual(len(data['items']),1)
        self.assertEqual(set(data['items'][0]),{'token','due'})
        self.assertNotIn('私人',str(data))
        p.evaluate("pins.ui['qx-alert'](pins.db.reminders[0].id)")
        p.wait_for_selector('#tray-state:has-text("已安排托盘通知")')
        p.evaluate("pins.profileEditor(pins.db.memories[0].id)")
        p.fill('[name=text]','私人会员已失效')
        with p.expect_response('**/tray-reminders'):
            p.click('#memory-form .primary')
        self.assertEqual(self.schedules[-1]['items'],[])
        self.assertGreater(self.schedules[-1]['revision'],data['revision'])

    def test_zoom_uses_one_plate_and_original_parents(self):
        p=self.page
        p.click('[data-a=close]')
        p.wait_for_selector('#thread-intro',state='hidden')
        p.evaluate("""()=>{
          for(let i=0;i<500;i++)pins.evidence.push({name:'样本'+i,id:'fixture'+i,
            domain:'坡地',topic:'土样',bv:'fixture',at:0,group:'坡地'});
          pins.openSpace('area');
        }""")
        p.wait_for_selector('#skypane')
        p.wait_for_timeout(300)
        x,y,count=p.evaluate("""()=>{
          const s=pins.space;
          window.beforeDial=s.dial.items;
          window.branch=s.cloudDraw.find(p=>p.kids.length>100);
          const rect=document.querySelector('#skypane').getBoundingClientRect();
          return [branch.X+rect.x,branch.Y+rect.y,branch.openKids]
        }""")
        p.mouse.move(x,y)
        for _ in range(4):
            p.mouse.wheel(0,-105)
            p.wait_for_timeout(225)
        self.assertTrue(p.evaluate("""()=>{
          const {dial,cloudDraw,all}=pins.space;
          return all.every(p=>p.rho===dial.rings[p.depth]) &&
            cloudDraw.every(p=>Math.abs(Math.hypot(p.X-dial.x,p.Y-dial.y)-dial.r*dial.rings[p.depth])<.001)
        }"""))
        result=p.evaluate("""()=>{
          const s=pins.space,rect=document.querySelector('#skypane').getBoundingClientRect();
          return [branch.X+rect.x,branch.Y+rect.y,branch.openKids,s.dial.items===beforeDial,
            s.cloudDraw.every(p=>s.atlas.byKey.get(p.key)===p&&!p.range),
            !!document.querySelector('dialog[open],.cloud-label small,.cloud-crumb'),
            document.querySelector('.cloud-core')?.textContent]
        }""")
        self.assertAlmostEqual(x,result[0],delta=3)
        self.assertAlmostEqual(y,result[1],delta=3)
        self.assertGreater(result[2],count)
        self.assertEqual(result[3:],[True,True,False,'总目'])
        for _ in range(4):
            p.mouse.wheel(0,105)
            p.wait_for_timeout(210)
        self.assertTrue(p.evaluate("!pins.space.flight && pins.space.cloudScale===1"))
        self.assertEqual(p.evaluate("branch.openKids"),count)
        self.assertFalse(self.errors)

    def test_turn_permissions(self):
        p=self.page
        p.evaluate("""()=>{
          document.documentElement.dataset.workspaceAgent='1';
          const d=document.createElement('div');
          d.innerHTML=pins.toolGrantSettings();
          document.body.append(d);
          const f=d.querySelector('form');
          f.elements.read_node.value='no';
          f.elements.edit_node.value='no';
          f.elements.list_maps.value='ask';
          f.requestSubmit();
        }""")
        questions=[]
        def decline(dialog):
            questions.append(dialog.message)
            dialog.dismiss()
        p.on('dialog',decline)
        self.send('一段调查材料可以怎样分类？')
        allowed=self.calls[-1]['_workbench']['toolGrants']
        self.assertIn('find_nodes',allowed)
        for k in ['read_node','edit_node','list_maps']:self.assertNotIn(k,allowed)
        self.assertTrue(any('列出导图' in q for q in questions))
        p.remove_listener('dialog',decline)
        p.once('dialog',lambda d:d.accept())
        allowed=p.evaluate("pins.chatToolGrants({personal:false},null,{researchAllowed:false})")
        self.assertIn('list_maps',allowed)
        for k in ['read_memory','read_node','edit_node','launch']:self.assertNotIn(k,allowed)

    def test_crowded_branches_keep_complete_stars_on_their_ring(self):
        result=self.page.evaluate("""()=>{
          const all=[],atlas={roots:[]};
          function node(parent,amount,e=false){
            const p={amount,parent,depth:parent?parent.depth+1:0,e,kids:[]};
            all.push(p); (parent?parent.kids:atlas.roots).push(p);return p
          }
          for(let i=0;i<11;i++){
            const root=node(null,i?20:420);
            for(let j=0;j<(i?4:47);j++){
              const group=node(root,1+j%6);
              for(let k=0;k<1+j%6;k++)node(group,1,true)
            }
          }
          pins.placeAtlas(atlas,all);
          for(const p of all){
            if(p.parent&&p.showAt<p.parent.showAt||p.rho!==atlas.rings[p.depth])return 'ring';
            if(p.revealOrder?.some((q,i,a)=>i&&q.showAt<a[i-1].showAt))return 'order';
            if(p.showAt>atlas.maxDetail)return 'unreachable';
          }
          for(const radius of [220,300,440,575,750,1000,1300,2000,5000]){
            const shown=all.filter(p=>p.showAt<=radius);
            for(let i=0;i<shown.length;i++){
              const a=shown[i];
              for(const b of shown.slice(i+1)){
                if(a.depth!==b.depth||!a.depth)continue;
                const gap=radius*Math.hypot(a.u-b.u,a.v-b.v);
                if(gap<(a.e?4:8)+(b.e?4:8))return 'overlap';
              }
            }
          }
          return 'ok'
        }""")
        self.assertEqual(result,'ok')

    def test_sky_rect_and_menu(self):
        p=self.page
        p.click('[data-a=close]')
        p.evaluate("pins.openSpace('area')")
        self.assertEqual(p.locator('#sky .seg,#sky [data-a=space],.cloud-label').count(),0)
        p.click('[data-a=sky-scale][data-id="+"]')
        p.wait_for_selector('.cloud-label')
        p.locator('.cloud-label').first.click(button='right')
        self.assertIn('星区',p.inner_text('#qx-objects'))
        p.click('#qx-objects [data-a=object-remove]')
        p.click('[data-a=close]')
        p.click('.sky-fit')
        r=p.locator('#skypane').bounding_box()
        p.keyboard.down('Shift')
        p.mouse.move(r['x']+4,r['y']+4);p.mouse.down()
        p.mouse.move(r['x']+r['width']-6,r['y']+r['height']-6,steps=4);p.mouse.up()
        p.keyboard.up('Shift')
        self.assertEqual(p.locator('#qx-objects .qx-object').count(),3)
        self.send('从基础讲起')
        self.assertEqual(len(self.calls[-1]['selectedObjects']),3)

class Workbook(unittest.TestCase):
    def test_preserve_zero_and_text(self):
        result=workbook.export([[0,'=2+2','<水>&土','甲\r\n乙','\x01'],[]])
        self.assertEqual(result['verifiedRows'],2)
        workbook.verify(base64.b64decode(result['file']),[['0','=2+2','<水>&土','甲\n乙',''],[]])
        with self.assertRaises(ValueError):workbook.verify(base64.b64decode(result['file']),[['wrong']])
        with self.assertRaises(ValueError):workbook.export([['🌲'*17000]])

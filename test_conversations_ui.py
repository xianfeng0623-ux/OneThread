"""No network, model calls or production user state."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import build
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


@unittest.skipUnless(sync_playwright and os.name == 'nt', 'Requires Playwright and Edge')
class ConversationsUI(unittest.TestCase):
    def test_reorganized_map_and_room_isolation(self):
        work = Path(os.environ.get('SHIWEN_TEST_DIR', build.ROOT.parents[1] / 'work'))
        work.mkdir(exist_ok=True)
        note = dict(engine='fixture', name='档案', claim='示例', body='原文示例', kind='字幕',
                    url='', time=1, question='依据', ask='', domain='资料', topic='档案')
        video = dict(bv='BV0000000000', title='示例', author='样本', lane='test', at=1, notes=[note],
                     duration=90, sub=1, asr=0, comments=0, parts=1, speech='', text=[])
        with tempfile.TemporaryDirectory(dir=work) as tmp, sync_playwright() as pw:
            target = Path(tmp) / 'isolated.html'
            with patch.object(build, 'snapshot', return_value=[video]):
                html = build.html().replace('normalize();render();threadOpening();runTracker();connectLive();',
                    'normalize(); save();render();runTracker();connectLive();')
            target.write_text(html, encoding='utf8')
            browser = pw.chromium.launch(channel='msedge', headless=True, args=['--disable-background-networking'])
            page = browser.new_page(offline=True)
            page.set_default_timeout(3500)
            errors = []
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.goto(target.as_uri())
            page.evaluate("""() => {
              const d=JSON.parse(localStorage.getItem('shiwen.personal.1'));
              d.chats=[{text:'旧消息',user:true}];
              d.minds=[{name:'示例图',id:'m1',status:'已暂停',journal:[],ignored:[],at:100,
                solution:{version:1,groups:[{id:1,name:'测试组',sections:{1:'文献'}}],paths:{src:[1,1]}},
                nodes:[{id:'root',title:'示例图',parent:'',proof:[]},{id:'src',title:'摘录',parent:'root',proof:[]}]}];
              localStorage.setItem('shiwen.personal.1',JSON.stringify(d));
            }""")
            def open_board():
                page.reload()
                page.click('#side [data-a=desk-enter][data-id=cases]')
                page.click('[data-a=open-map][data-id=m1]')
            def edit(title):
                page.fill('#branch-form input', title)
                page.click('#branch-form .primary')
            open_board()
            page.click('[data-a=plan-edit][data-id=g1]')
            edit('修订组')
            page.click('[data-a=plan-edit][data-id=g1]')
            page.click('[data-a=plan-child][data-id=g1]')
            edit('补充项')
            page.click('[data-a=chat]')
            page.select_option('#chat-room', 'general')
            self.assertIn('旧消息', page.inner_text('#conversation'))
            page.fill('#speak textarea', '保留草稿')
            page.click('[data-a=chat-create]')
            self.assertEqual(page.input_value('#speak textarea'), '')
            self.assertNotIn('旧消息', page.inner_text('#conversation'))
            page.fill('#speak textarea', '把导图标题改成「新的题目」')
            page.press('#speak textarea', 'Enter')
            self.assertEqual(page.inner_text('.plan-card.origin b'), '示例图')
            page.click('[data-a=chat-commit]')
            self.assertIn('已保存', page.inner_text('#conversation'))
            page.select_option('#chat-room', 'general')
            self.assertEqual(page.input_value('#speak textarea'), '保留草稿')
            self.assertNotIn('新的题目', page.inner_text('#conversation'))
            page.keyboard.press('Escape')
            page.evaluate("""() => {
              const d=JSON.parse(localStorage.getItem('shiwen.personal.1'));
              const a=d.minds[0].solution;
              a.version=2; a.groups[0].id=9; a.paths.src[0]=9;
              localStorage.setItem('shiwen.personal.1',JSON.stringify(d))
            }""")
            open_board()
            self.assertEqual(page.inner_text('.plan-card.origin b'), '新的题目')
            self.assertEqual(page.inner_text('[data-card=g9] b'), '修订组')
            page.click('[data-a=plan-focus][data-id=g9]')
            self.assertEqual(page.inner_text('[data-card^=own_] b'), '补充项')
            page.set_viewport_size({'width':390, 'height':780})
            self.assertTrue(page.locator('.plan-pencil svg').first.is_visible())
            self.assertFalse(errors)
            browser.close()

    def test_memory_consent_and_source_retirement(self):
        work = Path(os.environ.get('SHIWEN_TEST_DIR', build.ROOT.parents[1] / 'work'))
        with tempfile.TemporaryDirectory(dir=work) as tmp, sync_playwright() as pw:
            with patch.object(build, 'snapshot', return_value=[]):
                html = build.html().replace('normalize();render();threadOpening();runTracker();connectLive();',"""
                normalize();render();chatWindow();
                db.permissions.personal='ask';
                db.chats=[{user:true,localId:'msg',text:'原话'},{inReplyTo:'msg',text:'回答'},{user:true,text:'其他内容'}];
                db.memories=[{id:'one',origin:'msg',text:'旧说法',version:1},{id:'two',text:'新说法',version:1}];
                window.testConsent=()=>{window.selection=memoryGrant({records:db.memories},chatRoom,db.memoryEpoch||0,null)};
                window.filtered=async()=>{
                    const grant=await window.selection;
                    return [grant.personal,grant.records.map(r=>r.id),memoryHistory(db.chats,grant.records).map(m=>m.text)]
                };
                window.retire=()=>{retireMemory(db.memories.shift());return memoryHistory(db.chats,[]).map(v=>v.text)};
                """)
            path=Path(tmp)/'consent.html'
            path.write_text(html,encoding='utf8')
            browser=pw.chromium.launch(channel='msedge',headless=True,args=['--disable-background-networking'])
            page=browser.new_page(offline=True)
            page.set_default_timeout(3500)
            page.goto(path.as_uri())
            page.evaluate('testConsent()')
            page.uncheck('.qx-memory-grant [name=personal]')
            page.uncheck('.qx-memory-grant input[value="0"]')
            page.click('.qx-memory-grant [value=grant]')
            page.wait_for_selector('.qx-memory-grant',state='detached')
            self.assertEqual(page.evaluate('filtered()'),[False,['two'],['其他内容']])
            page.evaluate('testConsent()')
            page.keyboard.press('Escape')
            page.wait_for_selector('.qx-memory-grant',state='detached')
            self.assertEqual(page.evaluate('filtered()'),[False,[],['其他内容']])
            self.assertEqual(page.evaluate('retire()'),['其他内容'])
            browser.close()

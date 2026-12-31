"""Browser regression test using a synthetic, network-isolated knowledge map."""
from pathlib import Path
import os
import tempfile
import unittest
from unittest.mock import patch
import build

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


@unittest.skipUnless(sync_playwright and os.name == 'nt', 'Requires Playwright and Edge')
class MapInteraction(unittest.TestCase):
    def test_zoom_locate_pan_and_click(self):
        note = dict(engine='fixture', name='观测样本', claim='示例引文', body='这是示例引文。',
                    kind='字幕', url='', time=1, question='样本是什么？', ask='', domain='数据', topic='观测')
        video = dict(bv='BV0000000000', title='示例', author='样本', lane='test', at=1, notes=[note],
                     duration=90, sub=1, asr=0, comments=0, parts=1, speech='', text=[])
        with patch.object(build, 'snapshot', return_value=[video]):
            html = build.html().replace("normalize();render();threadOpening();runTracker();connectLive();", """
                normalize();
                db.userTrails=Array.from({length:6},(_,i)=>({id:'test'+i,name:'路径'+i,parent:'test'+(i-1),at:now()-8+i}));
                db.userTrails.push({id:'other',name:'另一条',at:now()-1});
                render();threadOpening();
            """)
        work = Path(os.environ.get('SHIWEN_TEST_DIR',build.ROOT.parents[1] / 'work'))
        work.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=work) as temp, sync_playwright() as pw:
            target = Path(temp) / 'offline.html'
            target.write_text(html, encoding='utf8')
            browser = pw.chromium.launch(channel='msedge', headless=True, args=['--disable-background-networking'])
            page = browser.new_page(viewport=dict(width=1440, height=900), offline=True)
            page.set_default_timeout(3000)
            errors = []
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.goto(target.as_uri())
            page.keyboard.press('Escape')
            self.assertFalse(page.locator('dialog[open]').count())
            def click(action):
                page.locator('[data-a="' + action + '"]').first.click()
            def no_popup():
                page.evaluate('() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(() => done(true))))')
                self.assertEqual(page.locator('dialog[open], .deep-note').count(), 0)
            page.locator('#side [data-a="desk-enter"][data-id="library"]').first.click()
            click('sky-index')
            page.fill('#star-find', note['name'])
            click('fly')
            no_popup()
            pane = page.locator('#skypane')
            box = pane.bounding_box()
            x, y = box['x'] + box['width']/2, box['y'] + box['height']/2
            page.mouse.move(x,y)
            for _ in range(5):
                page.mouse.wheel(0, -120)
                no_popup()
            # Rapid wheel input accumulates in a single animated camera target.
            page.wait_for_function("""() => {
                const scale = document.querySelector('.scaleText').innerText;
                const settled = scale === window.previousMapScale;
                window.previousMapScale = scale;
                return settled && parseInt(scale) > 800;
            }""")
            self.assertGreater(int(page.locator('.scaleText').inner_text().rstrip('%')), 800)
            page.mouse.down()
            page.mouse.move(x+35,y+20,steps=5)
            page.mouse.up()
            no_popup()
            label = page.locator('.starName[title="观测样本"]')
            # Search centers the target. The label can move above or below the star.
            page.mouse.click(x+35,y+20)
            self.assertIn('概念档案',page.locator('#dialog').inner_text())
            self.assertIn(note['name'],page.locator('#dialog').inner_text())
            page.keyboard.press('Escape')
            no_popup()
            before=label.bounding_box()
            original=label.element_handle()
            for offset in [1,3,-2,2,0]:
                page.mouse.move(before['x']+offset,before['y']+before['height']*.5)
                no_popup()
                self.assertTrue(original.evaluate('el=>el.isConnected'))
                self.assertEqual(before,label.bounding_box())
            label.click()
            self.assertTrue(page.locator('#dialog [data-a=reader]').count())
            page.keyboard.press('Escape')
            pane.focus()
            page.keyboard.press('Minus')
            no_popup()
            page.locator('#side [data-a="desk-enter"][data-id="world"]').first.click()
            pane.wait_for()
            page.mouse.move(x,y)
            page.mouse.down()
            page.mouse.move(x+20,y+20,steps=4)
            page.mouse.up()
            click('trace-clock')
            play=page.locator('#trace-clock [data-a=trace-play]')
            rate=page.get_by_role('slider',name='播放速度')
            rate.press('Home')
            self.assertEqual(rate.input_value(),'0.25')
            play.click()
            rate.press('ArrowRight')
            self.assertEqual(rate.input_value(),'0.5')
            self.assertEqual(play.inner_text(),'暂停')
            page.wait_for_function("() => document.querySelector('#trace-clock input').valueAsNumber>=1")
            self.assertGreater(page.locator('#skyHits .qx-pulse').count(),0)
            play.click()
            self.assertEqual(play.inner_text(),'播放')
            slider=page.locator('#trace-clock input[aria-label=调查时间轴]')
            paused=slider.input_value()
            page.wait_for_timeout(950)
            self.assertEqual(slider.input_value(),paused)
            slider.press('End')
            self.assertEqual(play.inner_text(),'重播')
            slider.press('ArrowLeft')
            self.assertEqual(play.inner_text(),'播放')
            slider.press('End')
            play.click()
            self.assertEqual(slider.input_value(),'0')
            page.locator('#trace-clock [data-a=trace-clock]').click()
            self.assertFalse(page.locator('#trace-clock').count())
            click('trace-clock')
            self.assertEqual(rate.input_value(),'0.5')
            rate.press('End')
            self.assertEqual(rate.input_value(),'4')
            page.locator('#trace-clock [data-a=trace-clock]').click()
            click('trace-solo')
            page.locator('[data-a=trace-only][data-id="own:test0"]').click()
            click('trace-clock')
            self.assertEqual(slider.get_attribute('max'),'5')
            follow=page.locator('[data-a=trace-follow]')
            self.assertEqual(follow.get_attribute('aria-pressed'),'true')
            play.click()
            page.wait_for_function("() => document.querySelector('[data-a=trace-play]').textContent==='重播'")
            self.assertIn('路径5',page.locator('#trace-clock output').first.inner_text())
            follow.click()
            self.assertEqual(follow.get_attribute('aria-pressed'),'false')
            click('trace-solo')
            self.assertEqual(page.locator('#trace-clock').count(),1)
            self.assertGreater(int(slider.get_attribute('max')),5)
            page.locator('#trace-clock [data-a=trace-clock]').click()
            page.reload()
            page.keyboard.press('Escape')
            self.assertFalse(page.locator('.start-corner').count())
            self.assertFalse(errors)
            browser.close()


    def test_sound_settings(self):
        with patch.object(build, 'snapshot', return_value=[]):
            html = build.html().replace('normalize();render();threadOpening();runTracker();connectLive();if(typeof threadStart==="function")threadStart();', """
                normalize();soundPrefs.quiet=false;navigate('settings');
                window.soundState=()=>[master?.gain.value,effectBus?.gain.value,!!bed];
            """)
        work = Path(os.environ.get('SHIWEN_TEST_DIR',build.ROOT.parents[1] / 'work'))
        with tempfile.TemporaryDirectory(dir=work) as tmp, sync_playwright() as pw:
            file = Path(tmp)/'volume.html'
            file.write_text(html, encoding='utf8')
            browser = pw.chromium.launch(channel='msedge', headless=True, args=['--disable-background-networking'])
            page = browser.new_page(offline=True)
            page.set_default_timeout(4000)
            errors = []
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.goto(file.as_uri())
            main = page.locator('.qx-mix [data-mix=volume]')
            effects = page.locator('.qx-mix [data-mix=effects]')
            self.assertEqual(effects.input_value(), '100')
            main.fill('45')
            effects.fill('25')
            page.locator('.qx-mix [data-a=audio-sample]').click()
            page.wait_for_function("()=>soundState()[1]===.25")
            page.locator('[data-a=desk-audio]').click()
            self.assertEqual(page.locator('.sound-rack [data-mix=effects]').input_value(), '25')
            page.locator('.sound-rack [data-mix=effects]').fill('0')
            page.wait_for_function("()=>soundState()[1]<.001 && soundState()[0]>.44")
            self.assertEqual(effects.input_value(),'0')
            page.locator('.sound-rack [data-choice=mode]').select_option('mute')
            self.assertIsNone(page.evaluate('soundState()[0]'))
            page.reload()
            self.assertEqual(main.input_value(),'45')
            self.assertEqual(effects.input_value(),'0')
            page.locator('[data-a=desk-audio]').click()
            self.assertEqual(page.locator('.sound-rack [data-choice=mode]').input_value(),'mute')
            self.assertFalse(errors)
            browser.close()

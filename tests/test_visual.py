"""Headless, offline regression on generated data only. No desktop capture."""
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
import build

@unittest.skipUnless(sys.platform=='win32','Windows desktop')
class Render(unittest.TestCase):
    def test_atlas(self):
        from playwright.sync_api import sync_playwright
        groups=['星体运动','自然生态','城市建筑','历史文献','文学艺术','海洋科学','信息科学','数学','声学']
        videos=[]
        for i,domain in enumerate(groups):
            notes=[dict(engine='fixture',name=domain+'样本'+str(j),claim='示例',body='示意图',kind='字幕',
                        url='',time=1,question='示例',ask='',domain=domain,topic='方向'+str(j%6)) for j in range(48)]
            videos.append(dict(bv=f'BV{i:010d}',title='演示',author='样本',lane='test',at=1,notes=notes,
                               duration=90,sub=1,asr=0,comments=0,parts=1,speech='',text=[]))
        with patch.object(build,'snapshot',return_value=videos):
            html=build.html().replace('normalize();render();threadOpening();runTracker();connectLive();','normalize();render();threadOpening();')
        with tempfile.TemporaryDirectory() as temp,sync_playwright() as pw:
            pagefile=Path(temp)/'example.html'
            pagefile.write_text(html,encoding='utf8')
            browser=pw.chromium.launch(channel='msedge',headless=True,args=['--disable-background-networking'])
            page=browser.new_page(offline=True,viewport=dict(width=1440,height=900))
            errors=[]
            page.on('pageerror',lambda e:errors.append(e.name))
            start=time.monotonic()
            page.goto(pagefile.as_uri())
            page.keyboard.press('Escape')
            page.locator('#side [data-a="desk-enter"][data-id="library"]').first.click(timeout=10000)
            pane=page.locator('#skypane')
            pane.wait_for(state='visible',timeout=10000)
            page.evaluate('document.fonts.ready')
            page.wait_for_timeout(700)
            self.assertGreater(pane.bounding_box()['width'],700)
            elapsed=time.monotonic()-start
            self.assertLess(elapsed,16)
            print('Offline 432-note atlas: %.2fs including 700ms settle'%elapsed)
            if os.getenv('OT_CAPTURE_DEMO')=='1':
                path=build.ROOT/'.work'/'demo.png'
                path.parent.mkdir(exist_ok=True)
                page.screenshot(path=str(path))
            self.assertFalse(errors)
            browser.close()

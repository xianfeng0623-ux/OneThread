"""Offline startup preflight. Never opens a user's profile or sends requests."""
from pathlib import Path
import os, sys, tempfile
if __name__=='__main__':
    root=Path(__file__).resolve().parent
    sys.path.insert(0,str(root))
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(LOCALAPPDATA=tmp,QIANXUN_DESKTOP='1',CN_DATA=tmp)
        import build,desktop,shiwen_agent,install_layout,knowledge_spaces
        from app.updater import packages
        knowledge_spaces.select_desktop('home')
        assert install_layout.DATA.is_relative_to(tmp) and 'qx-mix' in build.html()

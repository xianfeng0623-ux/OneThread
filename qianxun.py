"""Windows user edition. Start separately from the development profile."""
import os
import sys
from pathlib import Path


def main():
    os.environ['QIANXUN_DESKTOP']='1'
    sys.dont_write_bytecode=True
    home=Path(__file__).resolve().parent
    if str(home) not in sys.path:sys.path.insert(0,str(home))
    import install_layout as layout
    if not layout.RELEASE:raise RuntimeError('unexpected launcher state')
    layout.DATA.mkdir(parents=True,exist_ok=True)
    for name in ('PYTHONPATH','PYTHONHOME','PYTHONUSERBASE','NODE_OPTIONS','NODE_PATH','PLAYWRIGHT_NODEJS_PATH'):
        os.environ.pop(name,None)
    os.environ['PYTHONNOUSERSITE']='1'
    os.environ['PYTHONDONTWRITEBYTECODE']='1'
    node_dir=layout.COMPONENTS/'node'
    if (node_dir/'node.exe').is_file():
        os.environ['PATH']=str(node_dir)+os.pathsep+os.environ.get('PATH','')
    if not any(item.startswith('--space=') for item in sys.argv):
        sys.argv.append('--space=home')
    import desktop
    desktop.start()


if __name__=='__main__':
    try:main()
    except Exception as exc:
        if '--serve' in sys.argv or sys.platform!='win32':raise
        import ctypes
        info='启动失败，请检查软件组件和本机数据目录的访问权限。'
        if isinstance(exc,ModuleNotFoundError):info='缺少运行组件，请修复安装。'
        elif isinstance(exc,PermissionError):info='无法访问软件或数据目录，请检查当前用户的读写权限。'
        ctypes.windll.user32.MessageBoxW(0,info+'\n'+type(exc).__name__,'一线千寻',0x10)
        sys.exit(1)

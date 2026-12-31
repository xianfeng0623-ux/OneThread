"""Separate the Windows application files from writable per-user data."""
from pathlib import Path
import os
import sys

ROOT = Path(__file__).resolve().parent
RELEASE = os.environ.get('QIANXUN_DESKTOP') == '1'
LAUNCHER = ROOT / '一线千寻.exe'
ENTRY = ROOT / ('qianxun.py' if RELEASE else 'desktop.py')
CHANNEL=(ROOT/'channel.txt').read_text(encoding='ascii').strip() if RELEASE and (ROOT/'channel.txt').is_file() else ('stable' if RELEASE else 'dev')
if CHANNEL not in ('stable','beta','dev'):raise ValueError('Invalid channel')
if RELEASE:
    local = Path(os.environ.get('LOCALAPPDATA', ''))
    if not local.is_absolute():
        raise OSError('当前 Windows 用户没有可用的本地应用数据目录')
    DATA = local / ('OneThreadBeta' if CHANNEL=='beta' else 'OneThread') / 'data'
else:
    DATA = ROOT / 'runtime'
COMPONENTS = ROOT / 'components'
CONNECTORS = COMPONENTS if RELEASE else ROOT/'connectors'
COLLECTOR = CONNECTORS/'cn-research'
MEDIA = CONNECTORS/'shiwen-cruise'
VINE = CONNECTORS/'shiwen-vine'
MEMORY = COMPONENTS/'memory' if RELEASE else ROOT/'.venvs/memory'


def desktop_command(space):
    args=['--space='+space]
    if RELEASE and LAUNCHER.is_file():return [str(LAUNCHER),*args]
    return [str(Path(sys.executable).with_name('pythonw.exe')),*(['-E','-s','-X','utf8'] if RELEASE else []),
            '-B',str(ENTRY),*args]


def collector_python(window=False):
    name = 'pythonw.exe' if window else 'python.exe'
    if RELEASE:
        return Path(sys.executable).with_name(name)
    return Path(sys.executable).with_name(name)


def node():
    if RELEASE:
        exe = COMPONENTS / 'node' / 'node.exe'
        if exe.is_file():
            return str(exe)
    import shutil
    return shutil.which('node.exe')

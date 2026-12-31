"""Recreate the local Windows candidate's components. No user settings or builds."""
import os
import sys
import shutil
from importlib import metadata
from pathlib import Path
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name as norm

ROOT=Path(__file__).resolve().parents[1]
DEST=ROOT/'components'
CN=ROOT.parent/'cn-research'
CRUISE=ROOT.parent/'shiwen-cruise'
VINE=Path(os.getenv('SHIWEN_VINE',r'D:\DSH\home\skills\shiwen-vine'))
TARGET=DEST/'cn-research'

def copy(src,rel):
    out=DEST/rel
    if not out.resolve().is_relative_to(DEST.resolve()) or src.is_symlink():
        raise ValueError(rel)
    out.parent.mkdir(parents=True,exist_ok=True)
    if not out.exists() or out.stat().st_size!=src.stat().st_size or out.stat().st_mtime_ns!=src.stat().st_mtime_ns:
        shutil.copy2(src,out)

def runtime(name):
    base=Path(sys.base_prefix)
    if sys.version_info[:2]!=(3,12) or sys.platform!='win32':raise RuntimeError('Windows Python 3.12 required')
    for file in ('python.exe','pythonw.exe','python312.dll','python3.dll','vcruntime140.dll','vcruntime140_1.dll','LICENSE.txt'):
        copy(base/file,Path(name)/file)
    for f in (base/'DLLs').iterdir():
        if f.suffix in ('.dll','.pyd') and 'tk' not in f.name:copy(f,Path(name)/'DLLs'/f.name)
    # Restrict to CPython modules. Never copy the host's site-packages or customizations.
    for f in (base/'Lib').iterdir():
        if f.stem not in sys.stdlib_module_names or f.stem in {'tkinter','idlelib','ensurepip','turtledemo'}:continue
        if f.is_file() and f.suffix=='.py':copy(f,Path(name)/'Lib'/f.name)
        elif f.is_dir():
            for child in f.rglob('*.py'):
                if 'test' not in child.parts:copy(child,Path(name)/child.relative_to(base))

def dependencies(source,name,roots):
    lib=source/'Lib/site-packages'
    target=DEST/name
    runtime(name)
    pkgs={norm(d.name):d for d in metadata.distributions(path=[str(lib)])}
    seen=set()
    todo=[(n,'') for n in roots.split()]
    while todo:
        key,extra=todo.pop()
        key=norm(key)
        if (key,extra) in seen:continue
        seen.add((key,extra))
        dist=pkgs[key]
        for line in dist.requires or []:
            dep=Requirement(line)
            if not dep.marker or dep.marker.evaluate({'extra':extra}):
                todo.extend((dep.name,e) for e in (dep.extras or {''}))
    lock=[]
    for key in sorted({k for k,e in seen}):
        dist=pkgs[key]
        lock.append(f'{dist.name}=={dist.version}')
        if not dist.files:raise ValueError(key)
        for file in dist.files:
            if '..' in file.parts or '__pycache__' in file.parts:continue
            if file.suffix in ('.pyc','.pyo') or file.name in ('.env','direct_url.json'):continue
            src=lib/file
            if not src.resolve().is_relative_to(lib.resolve()):raise ValueError(file)
            if src.is_file():copy(src,Path(name)/'Lib/site-packages'/file)
    (ROOT/'tools'/(target.parent.name+'-'+target.name+'.lock')).write_text('\n'.join(lock)+'\n',encoding='utf8')
    print(name,len(lock),'packages',flush=True)

def collector_source(name):
    # The old reader used the application directory for mutable connector state.
    # Worker processes always receive a private, task-specific CN_DATA directory.
    fixes={
        'store_db': [('load_dotenv(ROOT / ".env")',''),
                     ('os.getenv("CN_DATA", ROOT / "data")','os.environ["CN_DATA"]')],
        'domestic_reader': [('PRIVATE=db.ROOT/','PRIVATE=db.DATA/')],
        'bili_reader': [('(CONNECTORS/"private").mkdir(exist_ok=True)','(s.DATA/"private").mkdir(exist_ok=True)'),
                        ('private=CONNECTORS/"private"','private=s.DATA/"private"')],
    }
    text=(CN/(name+'.py')).read_text(encoding='utf8')
    for old,new in fixes.get(name,[]):
        if text.count(old)!=1:raise RuntimeError('review connector '+name)
        text=text.replace(old,new)
    (TARGET/(name+'.py')).write_text(text,encoding='utf8')

def prepare():
    dependencies(CN/'.venv','python',
        'feedparser httpx python-dotenv defusedxml faster-whisper av jieba setuptools opencc-python-reimplemented '
        'imageio-ffmpeg beautifulsoup4 aiotieba playwright pywin32 PyYAML requests tokenizers onnxruntime packaging lxml mcp')
    dependencies(ROOT/'runtime/mem0-env','memory','mem0ai qdrant-client onnxruntime tokenizers')
    node=Path(shutil.which('node.exe') or '')
    if not node.is_file():raise RuntimeError('Node runtime required')
    copy(node,Path('node/node.exe'))
    for name in ['domestic.py','qq_store.py']:
        copy(VINE/name,Path('shiwen-vine')/name)
    vine=(VINE/'vine.py').read_text(encoding='utf8')
    old='exe=self.root/(".venv/Scripts/python.exe" if os.name=="nt" else ".venv/bin/python")'
    if vine.count(old)!=1:raise RuntimeError('review vine reader')
    (DEST/'shiwen-vine/vine.py').write_text(vine.replace(old,'exe=self.root.parent/"python/python.exe"'),encoding='utf8')
    for name in ('cn bili bili_reader community archives forums intake research international zhihu_creator '
                 'domestic_reader sources store_db transcribe').split():
        collector_source(name)
    for name in ['forums.json','package.json','package-lock.json']:
        copy(CN/'connectors'/name,Path('cn-research/connectors')/name)
    (TARGET/'connectors/reader.json').write_text('{"version":1,"stateDir":"./private/state","credentialsFile":"./private/bili.local.json"}',encoding='utf8')
    packages=CN/'connectors/node_modules'
    for f in packages.rglob('*'):
        if f.is_file() and '.bin' not in f.parts and f.name not in {'.env','.npmrc'}:
            if not f.resolve().is_relative_to(packages.resolve()):raise ValueError(f)
            copy(f,Path('cn-research')/f.relative_to(CN))
    for file in ['config.json','model.bin','tokenizer.json','vocabulary.txt']:
        rel=Path('models/whisper-small')/file
        copy(CRUISE/rel,Path('shiwen-cruise')/rel)
    src=(CRUISE/'speech.py').read_text(encoding='utf8')
    speech='import re,bili\nfrom pathlib import Path\nMODEL=Path(__file__).parent/"models/whisper-small"\n'
    speech+=src[src.index('def run_asr('):src.index('def record(')]
    (DEST/'shiwen-cruise/speech.py').write_text(speech,encoding='utf8')

if __name__=='__main__':prepare()

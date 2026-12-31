"""Check the candidate in place. No archive, external calls or changes to user state."""
import json,os,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path(os.environ.get('OT_STAGE',Path(__file__).resolve().parents[1])).resolve()
PARTS=ROOT/'components'
PYTHON=PARTS/'python/python.exe'

def inspect():
    required=['qianxun.py','desktop.py','shell.html','shiwen.ico','read_frames.ps1',
              'components/python/pythonw.exe','components/python/python.exe','components/memory/python.exe',
              'components/node/node.exe','components/cn-research/cn.py','components/shiwen-vine/vine.py',
              'components/shiwen-cruise/models/whisper-small/model.bin','models/bge-small-zh-v1.5/model_quantized.onnx']
    for item in required:
        if not (ROOT/item).is_file():raise RuntimeError('Missing '+item)
    files=[p for p in ROOT.iterdir() if p.is_file() and (p.suffix in {'.py','.js','.mjs','.css','.html','.ico','.svg','.ps1','.txt','.json','.md'} or p.name in ('VERSION','LICENSE'))
           and not p.name.startswith('test_') and p.name!='compare_memory.py']
    for folder in ('models','vendor','components','app'):
        for p in (ROOT/folder).rglob('*'):
            if '__pycache__' in p.parts or p.suffix in ('.pyc','.pyo') or p.name=='direct_url.json':continue
            if p.is_symlink() or not p.resolve().is_relative_to(ROOT):raise RuntimeError(f'Unexpected external link {p}')
            if not p.is_file():continue
            from privacy import check_path
            check_path(str(p.relative_to(ROOT)),p)
            if (p.suffix.lower() in ('.sqlite','.db','.sqlite3','.dpapi','.lnk','.key') or
                p.name.lower() in {'.env','agent-models.json','cookies','cookies.txt','login data','bili.local.json','pyvenv.cfg'}
                or 'connectors/private' in p.as_posix()):
                raise RuntimeError(f'Unexpected state {p}')
            files.append(p)
    print(len(files),'candidate files,',sum(f.stat().st_size for f in files)//1048576,'MiB',flush=True)
    return files

CHECK=r"""
import sys,os,json
from pathlib import Path
root=Path.cwd()
sys.path.insert(0,str(root))
import install_layout as layout
assert Path(sys.base_prefix)==layout.COMPONENTS/'python'
assert layout.RELEASE and layout.DATA.is_relative_to(Path(os.environ['LOCALAPPDATA']))
import knowledge_spaces as spaces
spaces.select_desktop('home')
assert spaces.active['id']=='home' and not spaces.allowed('collector')
# select_desktop clears inherited connector paths. Set the isolated location before imports.
collector=(layout.DATA/'collector').resolve()
assert collector.is_relative_to(Path(os.environ['LOCALAPPDATA']).resolve(strict=True))
os.environ['CN_DATA']=str(collector)
import desktop,agent_models,build,live_sources,web_search,semantic_index,win32api
assert not build.snapshot() and 'qx-mix' in build.html()
import shiwen_agent, qrcode
qrcode.make('offline').get_image()
assert Path(web_search.node()).parent==layout.COMPONENTS/'node'
assert Path(live_sources.vine.__file__).parent==layout.VINE
import media_text,speech,cn
assert speech.MODEL.resolve(strict=True)==(layout.MEDIA/'models/whisper-small').resolve(strict=True), 'Unexpected speech model location'
assert cn.s.DATA.resolve()==collector, 'Unexpected collector data location'
assert semantic_index.encoder()
import memory_bridge
rank=memory_bridge.recall('机器视觉',['摄像机与机器视觉','山川与湖泊'])
assert rank and rank[0][0]==0
config=agent_models.public(agent_models.load())
if sys.argv[1]=='first':
    assert config['providers']==[] and config['default']=={}
    config['providers']=[dict(id='example',name='test',mode='auto',url='https://example.invalid/v1',models=['first'])]
    config['default']=dict(provider='example',model='first',effort='default')
    agent_models.command(dict(config,op='save'))
else:
    assert config['default']['model']=='first' and len(config['providers'])==1
print(sys.argv[1], 'isolated profile, collector, offline BGE + Mem0, model settings OK')
"""

if __name__=='__main__':
    inspect()
    with tempfile.TemporaryDirectory() as tmp:
        # Windows runner TEMP can use an 8.3 alias. Compare physical paths.
        tmp=str(Path(tmp).resolve(strict=True))
        env=dict(os.environ,LOCALAPPDATA=tmp,CN_DATA=str(Path(tmp)/'collector'),QIANXUN_DESKTOP='1')
        for step in ['first','restart']:
            subprocess.run([str(PYTHON),'-I','-B','-X','utf8','-c',CHECK,step],cwd=ROOT,env=env,check=True,timeout=90)
        subprocess.run([str(PARTS/'node/node.exe'),'-e',"import('./components/cn-research/connectors/node_modules/@bili-agent-kit/core/dist/index.mjs').then(s=>{if(!s.BiliKit)process.exit(1)})"],cwd=ROOT,env=env,check=True,timeout=20)

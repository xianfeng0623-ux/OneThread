"""Build from the index in a fresh staging area. No user runtime files."""
import argparse, base64, concurrent.futures, hashlib, json, os, shutil, subprocess, sys, zipfile
from pathlib import Path
from privacy import scan, check_path, ROOT, git
sys.path.insert(0,str(ROOT))
from app.updater import packages as pkg

def category(name):
    if name.startswith('components/memory/'):return 'memory'
    if name.startswith(('components/node/','components/cn-research/connectors/node_modules/','vendor/dsh-search/')):return 'node'
    if name.startswith('components/shiwen-cruise/models/'):return 'speech'
    if name.startswith('components/python/'):
        if name.split('/')[4:5] and name.split('/')[4].lower().split('-')[0].split('.')[0] in ('av','ctranslate2','faster_whisper','imageio_ffmpeg','hf_xet'):
            return 'speech'
        return 'engine'
    if name.startswith('models/'):return 'semantic'
    if name.startswith('components/'):return 'connectors'
    if name.startswith('vendor/'):return 'libraries'
    return 'core'

def desc(path):
    return dict(name=path.name,sha256=pkg.digest(path),size=path.stat().st_size)

def compress(stage,files,dest):
    names={}
    with zipfile.ZipFile(dest,'w') as z:
        for path in sorted(files):
            name=path.relative_to(stage).as_posix()
            entry=zipfile.ZipInfo(name)
            entry.compress_type=zipfile.ZIP_DEFLATED
            hasher=hashlib.sha256()
            with path.open('rb') as src,z.open(entry,'w') as dst:
                while chunk:=src.read(512*1024):
                    dst.write(chunk);hasher.update(chunk)
            names[name]=hasher.hexdigest()
    return dict(**desc(dest),files=names,tree=hashlib.sha256(pkg.canonical(names)).hexdigest())

def build_source(stage):
    scan()
    if git('diff','--name-only'):raise SystemExit('Stage tracked modifications before building')
    for name in git('ls-files','-z').decode().split('\0'):
        if not name:continue
        p=Path(name)
        top=p.parts[0]
        if len(p.parts)==1:
            if name not in ('VERSION','LICENSE','使用说明.md','THIRD_PARTY_NOTICES.md') and (
                p.suffix not in ('.py','.html','.mjs','.ico','.svg','.ps1') or name.startswith(('test_','compare_','check_'))):continue
        elif top not in ('vendor','models','app'):continue
        if name.startswith('vendor/harness/bin/'):continue
        f=stage/p
        f.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(ROOT/p,f)
    modules=Path('vendor/dsh-search/node_modules')
    if not (ROOT/modules/'smol-toml').is_dir():raise RuntimeError('Run scripts/setup.ps1 first')
    for p in (ROOT/modules).rglob('*'):
        if not p.is_file() or '.bin' in p.parts:continue
        if not p.resolve().is_relative_to(ROOT/modules):raise ValueError('External node file')
        rel=p.relative_to(ROOT)
        check_path(rel.as_posix())
        (stage/rel.parent).mkdir(parents=True,exist_ok=True)
        shutil.copyfile(p,stage/rel)
    if not (ROOT/'connectors/cn-research/connectors/node_modules/@bili-agent-kit/core/dist/index.mjs').is_file():
        raise RuntimeError('Missing platform adapter')
    subprocess.run([sys.executable,'-B',str(ROOT/'tools/prepare_windows.py')],check=True)

def compile_exe(name,target,work,version,beta,key):
    src=(ROOT/'packaging'/(name+'.cs')).read_text(encoding='utf8')
    src=src.replace('@VERSION@',version).replace('@APPID@','OneThread.Desktop.Beta' if beta else 'OneThread.Desktop')
    src=src.replace('@KEY@',key).replace('@CHANNEL@','beta' if beta else 'stable')
    source=work/(name+'.cs')
    source.write_text(src,encoding='utf-8-sig')
    compiler=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    subprocess.run([str(compiler),'/nologo','/target:winexe','/platform:x64','/optimize+','/r:System.Web.Extensions.dll',
                    '/win32icon:'+str(ROOT/'onethread.ico'),'/out:'+str(target),str(source)],check=True)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('work',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('nsis',type=Path)
    parser.add_argument('--channel',choices=['stable','beta'],default='stable')
    args=parser.parse_args()
    work=args.work.resolve();out=args.output.resolve()
    if any(p.is_relative_to(ROOT) for p in (work,out)):raise ValueError('Choose external directories')
    work.mkdir(parents=True,exist_ok=True);out.mkdir(parents=True,exist_ok=True)
    if any(out.iterdir()):raise ValueError('Output must be empty')
    stage=work/'app'
    stage.mkdir()
    os.environ['OT_STAGE']=str(stage)
    version=(ROOT/'VERSION').read_text().strip()
    pkg.version(version)
    beta=args.channel=='beta'
    build_source(stage)
    key=os.environ.get('OT_UPDATE_PUBLIC','').strip()
    if key:
        if len(base64.b64decode(key,validate=True)) not in (384,512):raise ValueError('Expected 3072/4096 bit public modulus')
        (stage/'release.pub').write_text(key,encoding='ascii')
        compile_exe('Online',out/f'OneThread-{version}-online-x64.exe',work,version,beta,key)
    (stage/'channel.txt').write_text(args.channel,encoding='ascii')
    compile_exe('Launcher',stage/'一线千寻.exe',work,version,beta,key)
    compile_exe('Switch',stage/'Switch.exe',work,version,beta,key)
    subprocess.run([sys.executable,'-B',str(ROOT/'tools/check_release.py')],check=True)
    groups={k:[] for k in pkg.REQUIRED+pkg.OPTIONAL}
    for p in stage.rglob('*'):
        if p.is_symlink():raise ValueError('Unsafe stage')
        if not p.is_file():continue
        name=p.relative_to(stage).as_posix()
        check_path(name,p)
        groups[category(name)].append(p)
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        tasks={k:pool.submit(compress,stage,v,out/f'OneThread-{k}.zip') for k,v in groups.items()}
        packs={k:f.result() for k,f in tasks.items()}
    metadata=dict(app='OneThread',version=version,channel=args.channel,schema=1)
    for flavor in ('standard','full'):
        included={k:v for k,v in packs.items() if flavor=='full' or k not in ('memory','speech')}
        (stage/'installed.json').write_bytes(pkg.canonical(dict(metadata,packages=included)))
        subprocess.run([sys.executable,'-B',str(ROOT/'tools/make_release.py'),str(stage),str(args.nsis.resolve()),
                        str(work/flavor),str(out),'--flavor',flavor],check=True)
    feed=dict(metadata,packages={k:{a:b for a,b in v.items() if a!='files'} for k,v in packs.items()},
              installer=desc(out/f'OneThread-{version}-standard-x64.exe'),notes=(ROOT/'CHANGELOG.md').read_text(encoding='utf8')[:750])
    (out/'manifest.json').write_bytes(pkg.canonical(feed))
    shutil.copyfile(ROOT/'使用说明.md',out/'使用说明.md')
    (out/'SHA256.txt').write_text(''.join(f'{pkg.digest(p)}  {p.name}\n' for p in sorted(out.iterdir())),encoding='utf8')
    print('Unsigned local build. No publish operation.')
if __name__=='__main__':main()

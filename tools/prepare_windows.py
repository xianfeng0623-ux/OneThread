"""Recreate the local Windows candidate's components. No user settings or builds."""
import csv
import os
import sys
import shutil
from importlib import metadata
from pathlib import Path
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name as norm

ROOT=Path(__file__).resolve().parents[1]
DEST=Path(os.environ.get('OT_STAGE',ROOT))/'components'
from fetch_models import LOCK,verify
from privacy import check_path, git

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

def dependencies(name):
    # Exactly the packages pinned for this interpreter. Never enumerate a host profile.
    runtime(name)
    source=ROOT/'.venvs'/name/'Lib/site-packages'
    pkgs={norm(d.name):d for d in metadata.distributions(path=[str(source)])}
    for line in (ROOT/'tools'/f'components-{name}.lock').read_text().splitlines():
        if not line.strip():continue
        req=Requirement(line)
        dist=pkgs[norm(req.name)]
        if not req.specifier.contains(dist.version) or not dist.files:raise ValueError(req.name)
        for file in dist.files:
            if '..' in file.parts or '__pycache__' in file.parts:continue
            if file.suffix in ('.pyc','.pyo') or file.name in ('.env','direct_url.json'):continue
            src=source/file
            if not src.resolve().is_relative_to(source.resolve()):raise ValueError(req.name)
            if not src.is_file():continue
            rel=Path(name)/'Lib/site-packages'/file
            copy(src,rel)
            if file.name=='RECORD' and file.parent.name.endswith('.dist-info'):
                # Omit pip's generated launchers and caches that we never ship.
                with src.open(encoding='utf8',newline='') as inp:
                    rows=[row for row in csv.reader(inp) if row and '..' not in Path(row[0]).parts
                          and '__pycache__' not in Path(row[0]).parts
                          and Path(row[0]).suffix not in ('.pyc','.pyo')
                          and Path(row[0]).name not in ('.env','direct_url.json')]
                with (DEST/rel).open('w',encoding='utf8',newline='') as out:
                    csv.writer(out,lineterminator='\n').writerows(sorted(rows))

def prepare():
    if DEST.exists() and any(DEST.iterdir()):raise ValueError('Use a fresh build directory')
    for name in ('python','memory'):dependencies(name)
    node=shutil.which('node.exe')
    if not node:raise RuntimeError('Node required')
    copy(Path(node),Path('node/node.exe'))
    indexed=set(git('ls-files','-z','connectors').decode().split('\0'))
    base=ROOT/'connectors'
    for p in base.rglob('*'):
        rel=p.relative_to(base)
        if not p.is_file() or '__pycache__' in rel.parts or '.bin' in rel.parts:continue
        if 'node_modules' not in rel.parts:
            if 'whisper-small' in rel.parts:
                if p.name not in LOCK:continue
                verify(p)
            elif p.relative_to(ROOT).as_posix() not in indexed:continue
            elif p.suffix!='.py' and p.name not in ('package.json','package-lock.json','reader.json','forums.json'):continue
        if not p.resolve().is_relative_to(base):raise ValueError('connector path')
        check_path(str(rel),p)
        copy(p,rel)

if __name__=='__main__':prepare()

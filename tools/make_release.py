"""Build a per-user Windows installer from the checked distribution file list."""
from pathlib import Path
import argparse,subprocess
ROOT=Path(__file__).resolve().parents[1]

def literal(s):
    return str(s).replace('$','$$')

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('stage',type=Path)
    parser.add_argument('--flavor',choices=['standard','full'],default='full')
    parser.add_argument('makensis',type=Path)
    parser.add_argument('work',type=Path)
    parser.add_argument('out',type=Path)
    args=parser.parse_args()
    out=args.out.resolve()
    work=args.work.resolve()
    for directory in (out,work):
        if directory.is_relative_to(ROOT):raise ValueError('Use an external output folder')
        directory.mkdir(exist_ok=True,parents=True)
    stage=args.stage.resolve()
    version=(stage/'VERSION').read_text().strip()
    beta=(stage/'channel.txt').read_text().strip()=='beta'
    title='一线千寻'+(' Beta' if beta else '')
    files=[]
    import json
    for component in json.loads((stage/'installed.json').read_text(encoding='utf8'))['packages'].values():
        files.extend(stage/name for name in component['files'])
    files=sorted(files+[stage/'installed.json'])
    dst=out/f'OneThread-{version}-{args.flavor}-x64.exe'
    copy=[];remove=[];folders=set();current=None
    for source in files:
        relative=source.relative_to(stage)
        if not source.is_file() or source.is_symlink():raise ValueError(source)
        if current!=relative.parent:
            current=relative.parent
            sub='' if current==Path('.') else '\\'+literal(current)
            copy.append('SetOutPath "$INSTDIR'+sub+'"')
        copy.append(f'File "{literal(source)}"')
        remove.append(f'Delete "$INSTDIR\\{literal(relative)}"')
        folders.update(relative.parents)
    for path in sorted(folders,key=lambda p:-len(p.parts)):
        if path.parts:remove.append(f'RMDir "$INSTDIR\\{literal(path)}"')
    for name,lines in [('files.nsh',copy),('remove.nsh',remove)]:
        (work/name).write_text('\n'.join(lines)+'\n',encoding='utf-8-sig')
    (work/'manifest.txt').write_text('\n'.join(str(p.relative_to(stage)) for p in files),encoding='utf8')
    template=(ROOT/'packaging/setup.nsi').read_text(encoding='utf8')
    (work/'build.nsi').write_text(template.replace('@VERSION@',version).replace('@FAMILY@','OneThreadBeta' if beta else 'OneThread').replace('@NAME@',title).replace('@OUT@',literal(dst)).replace('@ICON@',literal(ROOT/'onethread.ico')),encoding='utf-8-sig')
    subprocess.run([str(args.makensis.resolve()),'/V2','/INPUTCHARSET','UTF8','build.nsi'],cwd=work,check=True)
    print(dst,dst.stat().st_size)
if __name__=='__main__':main()

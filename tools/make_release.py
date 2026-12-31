"""Build a per-user Windows installer from the checked distribution file list."""
from pathlib import Path
import argparse,subprocess
from check_release import ROOT,inspect

def literal(s):
    return str(s).replace('$','$$')

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('makensis',type=Path)
    parser.add_argument('work',type=Path)
    parser.add_argument('out',type=Path)
    args=parser.parse_args()
    out=args.out.resolve()
    work=args.work.resolve()
    for directory in (out,work):
        if directory.is_relative_to(ROOT):raise ValueError('Use an external output folder')
        directory.mkdir(exist_ok=True,parents=True)
    files=sorted(inspect()+[ROOT/'一线千寻.exe'])
    dst=out/'一线千寻-Setup-1.0.1-x64.exe'
    copy=[];remove=[];folders=set();current=None
    for source in files:
        relative=source.relative_to(ROOT)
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
    (work/'manifest.txt').write_text('\n'.join(str(p.relative_to(ROOT)) for p in files),encoding='utf8')
    template=(ROOT/'tools/setup.nsi').read_text(encoding='utf8')
    (work/'build.nsi').write_text(template.replace('@OUT@',literal(dst)).replace('@ICON@',literal(ROOT/'onethread.ico')),encoding='utf-8-sig')
    subprocess.run([str(args.makensis.resolve()),'/V2','/INPUTCHARSET','UTF8','build.nsi'],cwd=work,check=True)
    print(dst,dst.stat().st_size)
if __name__=='__main__':main()

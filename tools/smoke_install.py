"""Install into a fresh non-default folder, without changing shortcuts or registration."""
from pathlib import Path
import hashlib, json, os, subprocess, sys, tempfile

def smoke(folder):
    version=(Path(__file__).resolve().parents[1]/'VERSION').read_text().strip()
    with tempfile.TemporaryDirectory(prefix='ot-test-') as tmp:
        tmp=str(Path(tmp).resolve(strict=True))
        path=Path(tmp)/'installation'
        data=Path(tmp)/'OneThread'/'data'
        data.mkdir(parents=True)
        sentinel=data/'example.txt'
        sentinel.write_bytes(b'keep')
        for flavor in ('standard','full'):
            exe=folder/f'OneThread-{version}-{flavor}-x64.exe'
            subprocess.run([str(exe.resolve()),'/S','/D='+str(path)],timeout=600,check=True)
            assert sentinel.read_bytes()==b'keep'
            metadata=json.loads((path/'installed.json').read_bytes())
            assert metadata['version']==version
            packs=metadata['packages']
            assert {'core','engine','node','semantic','libraries','connectors'}<=set(packs)
            for k in ['memory','speech']:
                assert (k in packs)==(flavor=='full')
            for item in packs.values():
                for name,digest in item['files'].items():
                    with (path/name).open('rb') as src:
                        assert hashlib.file_digest(src,'sha256').hexdigest()==digest,name
            subprocess.run([str(path/'components/python/python.exe'),'-I','-B','-X','utf8','update_probe.py'],
                           cwd=path,env=dict(os.environ,LOCALAPPDATA=tmp),check=True,timeout=100)
            print(flavor,'verified',sum(len(p['files']) for p in packs.values()),'installed files',flush=True)
if __name__=='__main__':smoke(Path(sys.argv[1]))

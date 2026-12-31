"""Sign artefacts in an approved environment. No key file or secret in arguments."""
import os, sys, base64, json, hashlib, zipfile
from pathlib import Path
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.updater import packages as pkg

def sign(folder,channel,key,public):
    raw=(folder/'manifest.json').read_bytes()
    envelope=pkg.canonical({'body':base64.b64encode(raw).decode(),
        'signature':base64.b64encode(key.sign(raw,padding.PKCS1v15(),hashes.SHA256())).decode()})
    feed=pkg.verify(envelope,public,channel)
    version=(Path(__file__).resolve().parents[1]/'VERSION').read_text().strip()
    if feed['version']!=version or feed['installer']['name']!=f'OneThread-{version}-standard-x64.exe':
        raise ValueError('Version mismatch')
    for item in [feed['installer'],*feed['packages'].values()]:
        f=folder/item['name']
        if f.stat().st_size!=item['size'] or pkg.digest(f)!=item['sha256']:raise ValueError('Bad file')
    with zipfile.ZipFile(folder/'OneThread-core.zip') as z:
        if z.read('release.pub').decode()!=public:raise ValueError('Untrusted build')
    expected={f'OneThread-{k}.zip' for k in pkg.OPTIONAL+pkg.REQUIRED}
    expected.update(f'OneThread-{version}-{k}-x64.exe' for k in ('online','standard','full'))
    expected.update(['manifest.json','SHA256.txt','使用说明.md'])
    if set(p.name for p in folder.iterdir())!=expected:raise ValueError('Unexpected artifacts')
    for p in folder.iterdir():
        if p.name=='SHA256.txt':continue
        if f'{pkg.digest(p)}  {p.name}' not in (folder/'SHA256.txt').read_text('utf8').splitlines():
            raise ValueError('Build hash mismatch')
    # Keep the published name stable when GitHub normalizes asset filenames.
    (folder/'使用说明.md').rename(folder/'README-zh-CN.md')
    sums=folder/'SHA256.txt'
    sums.write_bytes(sums.read_text('utf8').replace('使用说明.md','README-zh-CN.md').encode('utf8'))
    (folder/'updates.json').write_bytes(envelope)
    with (folder/'SHA256.txt').open('a',encoding='utf8') as out:
        out.write(hashlib.sha256(envelope).hexdigest()+'  updates.json\n')
if __name__=='__main__':
    try:
        secret=base64.b64decode(os.environ.pop('OT_SIGN_PRIVATE'),validate=True)
        key=serialization.load_pem_private_key(secret,password=None)
        sign(Path(sys.argv[1]),sys.argv[2],key,os.environ['OT_UPDATE_PUBLIC'].strip())
    except Exception:
        raise SystemExit('Signing blocked. Check approved key, version, channel and build files.') from None

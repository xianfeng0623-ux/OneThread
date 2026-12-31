"""Only public, pinned model files. No ambient HF tokens or user cache."""
from pathlib import Path
import hashlib, json, shutil, urllib.request
ROOT=Path(__file__).resolve().parents[1]
LOCK=json.loads((ROOT/'tools/whisper.lock.json').read_text())
URL='https://huggingface.co/Systran/faster-whisper-small/resolve/536b0662742c02347bc0e980a01041f333bce120/'
DEST=ROOT/'connectors/shiwen-cruise/models/whisper-small'

def verify(path):
    with path.open('rb') as stream:
        if hashlib.file_digest(stream,'sha256').hexdigest()!=LOCK[path.name.removesuffix('.part')]:
            raise ValueError('Invalid model: '+path.name)

if __name__=='__main__':
    DEST.mkdir(parents=True,exist_ok=True)
    for name in LOCK:
        target=DEST/name
        if not target.is_file():
            part=DEST/(name+'.part')
            with urllib.request.urlopen(URL+name,timeout=120) as response,part.open('wb') as out:
                shutil.copyfileobj(response,out)
            verify(part)
            part.replace(target)
        verify(target)
        print(name,'OK')

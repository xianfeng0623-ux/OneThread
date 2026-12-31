from pathlib import Path
import os,sys,re,json,subprocess
from difflib import SequenceMatcher
ROOT=Path(__file__).resolve().parent
import install_layout
sys.path[:0]=[str(install_layout.COLLECTOR),str(install_layout.MEDIA)]
import bili_reader as br
import bili, imageio_ffmpeg

def run(cmd,**kw):
    return subprocess.run(cmd,timeout=150,check=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),
        capture_output=True,encoding='utf8',errors='replace',**kw)
def ocr(folder):
    shell=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    result=run([str(shell),'-NoProfile','-NonInteractive','-File',str(ROOT/'read_frames.ps1')],cwd=folder)
    for line in result.stdout.splitlines():
        if line.startswith('{'):yield json.loads(line)

def read_frames(path,duration,bv,part,title):
    folder=path.parent
    interval=max(5,int(duration/18)+1)
    proc=run([imageio_ffmpeg.get_ffmpeg_exe(),'-nostdin','-loglevel','info','-i',str(path),'-an','-vf',
        f"select='isnan(prev_selected_t)+gte(t-prev_selected_t,{interval}*1.7)+gte(t-prev_selected_t,{interval})*gt(scene,0.12)',scale='min(1280,iw)':-2,showinfo",
        '-fps_mode','vfr','-frames:v','20','frame-%03d.png'],cwd=folder)
    marks=[float(x) for x in re.findall(r'pts_time:\s*([\d.]+)',proc.stderr)]
    out=[];last=''
    for res in ocr(folder):
        index=int(res['file'][6:9])-1
        if index>=len(marks):continue
        sec=marks[index]
        body=re.sub(r'(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])','',res['text'] or '').strip()
        if len(body)<6 or SequenceMatcher(None,body,last).ratio()>.95:continue
        last=body
        out.append(dict(uid=f"ocr:{bv}:{part}:{sec}",source='bilibili',thread=bv,kind="ocr",title=title,
            body=body[:2200],part=part,start=sec,url=bili.url(bv,part,sec)))
    return out
def process(bv,part,asr,frames):
    result=br.media(bv,part,kind='video' if frames else 'audio',quality=32,authorized=True)
    if result.get('status')!='ok' and frames and asr:
        result=br.media(bv,part,kind='audio',authorized=True);frames=False
    if result.get('status')!='ok':return {'error':result.get('code','素材不可用')}
    path=Path(result['media']['file']).resolve()
    if not path.is_relative_to(Path.cwd().resolve()/'media'):raise ValueError('media path')
    data=br.call('video',{'bvid':bv})
    duration=next((p['duration'] for p in data.get('pages',[]) if p['page']==part),data.get('duration',0))
    title=data.get('title',bv)
    rows=[];errors=[]
    try:
        if frames:
            try:rows.extend(read_frames(path,duration,bv,part,title))
            except Exception as e:errors.append('OCR '+type(e).__name__)
        if asr:
            try:
                import speech
                items=speech.run_asr({'bv':bv,'title':title},path,lambda s:None,lambda:False)
                for i,item in enumerate(items):
                    item.update(part=part,uid=f'asr:{bv}:{part}:{i}',url=bili.url(bv,part,item['start']))
                rows.extend(items)
            except Exception as e:errors.append('ASR '+type(e).__name__)
    finally:
        path.unlink(missing_ok=True)
    return {'rows':rows,'error':' / '.join(errors)}
if __name__=='__main__':
    try:
        if sys.argv[5:]==['--scoped']:
            from bili_worker import bind
            bind(br,json.load(sys.stdin))
        obj=process(sys.argv[1],*map(int,sys.argv[2:5]))
    except Exception as e:obj={'error':type(e).__name__}
    Path('text.json').write_text(json.dumps(obj,ensure_ascii=False),encoding='utf8')

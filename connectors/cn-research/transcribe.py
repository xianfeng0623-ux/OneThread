"""Batch speech recognition for local files with a user-selected local model."""
import argparse
import json
import bili
from opencc import OpenCC
simplify=OpenCC("t2s").convert
import sys
from pathlib import Path
import intake
from store_db import INBOX

def write_segments(path,segments,out):
    bv,part=bili.filename(path)
    group=bv or path.stem
    tmp=out.with_suffix(".part")
    count=0
    with tmp.open("w",encoding="utf-8") as f:
        for i,seg in enumerate(segments):
            if not seg.text.strip():
                continue
            d=dict(source="bilibili" if bv else "local",kind="asr",title=path.stem,thread=group,
                   start=seg.start,end=seg.end,part=part,body=simplify(seg.text.strip()),id=f"asr:{path.stem}:{i}")
            if bv:
                d["url"]=bili.url(group,part,seg.start)
            f.write(json.dumps(d,ensure_ascii=False)+"\n")
            count+=1
    if not count:
        raise ValueError("未识别到语音")
    tmp.replace(out)
    return count

def main():
    p=argparse.ArgumentParser()
    p.add_argument("folder",type=Path)
    p.add_argument("--model",type=Path,default=Path(__file__).parent/"models/whisper-base")
    p.add_argument("--language",default="zh")
    args=p.parse_args()
    if not args.model.is_dir() or not args.folder.is_dir():
        p.error("请选择本地 CTranslate2 模型目录和音视频目录")
    from faster_whisper import WhisperModel
    model=WhisperModel(str(args.model.resolve()),device="cpu",compute_type="int8",local_files_only=True)
    dest=INBOX/"asr"
    dest.mkdir(exist_ok=True)
    failed=0
    for path in args.folder.iterdir():
        if path.suffix.lower() not in (".mp4",".mkv",".webm",".mov",".m4a",".wav",".mp3",".flac"):
            continue
        out=dest/(path.name+".jsonl")
        if out.exists() and out.stat().st_mtime>=path.stat().st_mtime:
            continue
        try:
            segments,_=model.transcribe(str(path),language=args.language,vad_filter=True)
            print(path.name,write_segments(path,segments,out))
        except Exception as exc:
            print(path.name,str(exc),file=sys.stderr)
            failed+=1
    result=intake.scan()
    print(result)
    return int(bool(failed or result["errors"]))
if __name__=="__main__":
    sys.exit(main())

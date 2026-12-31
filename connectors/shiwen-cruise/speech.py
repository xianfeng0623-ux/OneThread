import re,bili
from pathlib import Path
MODEL=Path(__file__).parent/"models/whisper-small"
def run_asr(video,path,progress,stopping):
    from faster_whisper import WhisperModel
    from opencc import OpenCC
    model=WhisperModel(str(MODEL),device="cpu",cpu_threads=4,compute_type="int8",local_files_only=True)
    simplified=OpenCC("t2s").convert
    words=re.findall(r"[A-Za-z][A-Za-z0-9+#.-]{1,20}",video["title"])[:8]
    if re.search(r"LLM|Agent|GPT|大模型|GraphRAG",video["title"],re.I):
        words.extend(["LLM","Token","Agent","Context","Prompt","RAG","MCP","Skill"])
    hints="，".join(dict.fromkeys(words))
    segments,info=model.transcribe(str(path),language=None,beam_size=3,condition_on_previous_text=False,
        vad_filter=True,vad_parameters={"min_silence_duration_ms":700},hotwords=hints or None)
    bv=video["bv"]
    rows=[]
    last=-1
    for seg in segments:
        if stopping():
            raise InterruptedError
        pct=int(100*seg.end/max(1,info.duration))
        if pct//5!=last:
            last=pct//5
            progress(f"本机语音转写 {pct}% · "+video["title"])
        text=simplified(seg.text.strip())
        if not text or seg.end<=seg.start or seg.no_speech_prob>.8 or (rows and rows[-1]["body"]==text):
            continue
        rows.append(dict(uid=f"asr:{bv}:1:{len(rows)}",source="bilibili",thread=bv,kind="asr",
            part=1,title=video["title"],start=seg.start,end=seg.end,body=text,url=bili.url(bv,1,seg.start)))
    return rows


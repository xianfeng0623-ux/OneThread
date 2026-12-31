"""Import user exports, without depending on a browser session."""
import bili
import community
import hashlib
import json
import re
import time
import threading
from pathlib import Path
import sources
import store_db as s

STAMP = r"(?:\d+:)?\d{1,2}:\d{2}[.,]\d{1,3}"
CUE = re.compile(r"^("+STAMP+r")\s*-->\s*("+STAMP+r").*$",re.M)
LOCK = threading.Lock()

def seconds(stamp):
    t=0.
    for x in stamp.replace(",",".").split(":"):
        t=t*60+float(x)
    return round(t,3)

def records(path):
    stem=path.stem
    bv,part=bili.filename(path)
    src="bilibili" if bv else "local"
    thread=bv or stem
    base="https://www.bilibili.com/video/"+thread if bv else ""
    prefix=sources.digest(str(path.relative_to(s.INBOX)))
    def cue(start,end,text,kind="transcript"):
        start,end=float(start),float(end)
        if not 0<=start<end<1e8 or not text.strip():
            raise ValueError("字幕时间或文本无效")
        return dict(source=src,uid=f"{prefix}:{start}:{end}",kind=kind,
                    title=stem,body=text,thread=thread,start=start,end=end,part=part,
                    url=bili.url(thread,part,start) if base else "")
    def row(x,ancestor=""):
        if not isinstance(x,dict):
            raise ValueError("每条内容须为 JSON 对象")
        if "from" in x and "to" in x:
            yield cue(x["from"],x["to"],x["content"])
            return
        group=str(x.get("thread") or thread)
        source=x.get("source") or src
        if source not in sources.LABELS:
            raise ValueError("未知来源")
        kind=x.get("kind","comment")
        if kind not in ("post","comment","transcript","asr","danmaku","article"):
            raise ValueError("未知内容类型")
        payload=x.get("content")
        message=payload.get("message") if isinstance(payload,dict) else payload
        body=x.get("body") or x.get("text") or message
        if not isinstance(body,str) or not body.strip():
            raise ValueError("缺少正文 body")
        url=x.get("url") or base
        if url and not re.match(r"^https?://",url):
            raise ValueError("链接必须为 http 或 https")
        ident=str(x.get("id") or x.get("rpid_str") or x.get("rpid") or sources.digest(body))
        parent=str(x.get("parent") or ancestor or "")
        number=bili.part_number(x.get("part",part))
        stamp=float(x["start"]) if x.get("start") is not None else None
        finish=float(x["end"]) if x.get("end") is not None else None
        if kind in bili.TIMED:
            if stamp is None or not 0<=stamp<1e8 or (finish is not None and not stamp<finish<1e8):
                raise ValueError("请提供有效的秒数时间戳")
            if not x.get("id"):
                ident=sources.digest(str(stamp)+"|"+body)
        if source=="bilibili" and bili.BV.fullmatch(group):
            url=bili.url(group,number,stamp)
        scope=f"{kind}:p{number}:" if kind in bili.TIMED else ""
        if parent=="0":
            parent=ancestor
        yield dict(source=source,uid="export:"+group+":"+scope+ident,title=x.get("title") or stem,
                   body=body,url=url,kind=kind,thread=group,
                   parent="export:"+group+":"+parent if parent else "",
                   start=stamp,end=finish,part=number,
                   published=int(x.get("published") or x.get("ctime") or 0) or None)
        for reply in x.get("replies") or []:
            yield from row(dict(source=source,thread=group,title=x.get("title") or stem,url=url) | reply,ident)
    if path.suffix.lower()==".xml":
        yield from bili.xml_records(path)
        return
    if path.suffix.lower() in (".htm",".html"):
        yield from community.tieba_html(path)
        return
    with path.open(encoding="utf-8-sig") as f:
        ext=path.suffix.lower()
        if ext==".jsonl":
            for line_no,line in enumerate(f,1):
                if line.strip():
                    try:
                        yield from row(json.loads(line))
                    except (ValueError,KeyError,TypeError) as e:
                        raise ValueError(f"第 {line_no} 行，{e}") from e
        elif ext==".json":
            obj=json.load(f)
            package=obj.get("data",obj) if isinstance(obj,dict) else obj
            if isinstance(package,dict) and isinstance(package.get("post_list"),list) and isinstance(package.get("thread"),dict):
                yield from community.tieba_rows(package)
                return
            if isinstance(obj,dict) and isinstance(obj.get("body"),list):
                obj=obj["body"]
            elif isinstance(obj,dict) and isinstance(obj.get("data"),dict) and "replies" in obj["data"]:
                obj=obj["data"]["replies"]
            for x in obj if isinstance(obj,list) else [obj]:
                yield from row(x)
        elif ext in (".srt",".vtt"):
            for block in re.split(r"\n[ \t]*\n",f.read()):
                m=CUE.search(block)
                if m:
                    yield cue(seconds(m[1]),seconds(m[2]),sources.plain(block[m.end():]))
        else:
            body=f.read().strip()
            if body:
                yield dict(source=src,uid="article:"+prefix,title=stem,kind="article",
                           url=base,thread=thread,body=body)

def scan():
    result={"written":0,"skipped":0,"errors":[]}
    with LOCK:
        for p in s.INBOX.rglob("*"):
            if p.suffix.lower() not in (".txt",".md",".json",".jsonl",".srt",".vtt",".xml",".htm",".html"):
                continue
            if not p.is_file() or not p.resolve().is_relative_to(s.INBOX):
                continue
            try:
                key=str(p.relative_to(s.INBOX))
                with p.open("rb") as f:
                    digest=hashlib.file_digest(f,"sha256").hexdigest()
                with s.db() as c:
                    c.execute("BEGIN IMMEDIATE")
                    if c.execute("SELECT 1 FROM files WHERE path=? AND digest=?",(key,digest)).fetchone():
                        result["skipped"]+=1
                        continue
                    count=0
                    def stream():
                        nonlocal count
                        for r in records(p):
                            count+=1
                            yield r
                    n=s.save(c,stream())
                    if not count:
                        raise ValueError("没有识别到有效条目")
                    c.execute("INSERT OR REPLACE INTO files VALUES(?,?,?)",(key,digest,count))
                result["written"]+=n
            except Exception as e:
                result["errors"].append(p.name+" · "+str(e)[:140])
    return result

def tick(force=False):
    now=int(time.time())
    with s.db() as c:
        ids=[r[0] for r in c.execute("SELECT id FROM watches WHERE due<=? OR ?",(now,force))]
    if not ids:
        return {}
    feeds=sources.refresh()
    files=scan()
    detail=f"{sum(r['ok'] for r in feeds)}/{len(feeds)} 个订阅源成功"
    import forums
    forum_status=forums.monitored()
    if forum_status:
        detail+=f" · {sum(r['ok'] for r in forum_status)}/{len(forum_status)} 个论坛成功"
    if files["errors"]:
        detail+=f" · {len(files['errors'])} 个文件出错"
    changes={wid:s.match(wid,detail) for wid in ids}
    import research
    for wid,n in changes.items():
        if n:
            research.monitor(wid)
    return changes

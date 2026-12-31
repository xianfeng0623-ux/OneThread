"""Resumable, bounded archives for source APIs that support stored research records."""
import json
import time
from uuid import uuid4
import bili
import bili_reader as reader
import forums
import store_db as db


class ArchiveError(ValueError):
    pass


def insert(c,provider,specification):
    job={"pending":[{"kind":"snapshot"}],"counts":{},"notes":[],"finished_steps":0}
    return c.execute("""INSERT INTO archive_jobs(provider,specification,state,status,updated)
        VALUES(?,?,?,'pending',?)""",
        (provider,json.dumps(specification,ensure_ascii=False),json.dumps(job),int(time.time()))).lastrowid


def new(provider,specification):
    with db.db() as c:
        job_id=insert(c,provider,specification)
    return show(job_id)


def bili_spec(bv,parts,subtitles,comment_pages,reply_pages,reply_roots,danmaku_segments):
    bv=bili.video_id(bv)
    if len(parts)>100 or not 0<=comment_pages<=100 or not 0<=reply_pages<=10:
        raise ArchiveError("最多 100 个分 P、100 页主评论、每个楼中楼 10 页")
    if not 0<=reply_roots<=100 or not 0<=danmaku_segments<=360:
        raise ArchiveError("楼中楼主题上限范围 0–100，弹幕分段上限范围 0–360")
    parts=sorted(set(bili.part_number(v) for v in parts))
    if not subtitles and not comment_pages and not danmaku_segments:
        raise ArchiveError("请至少选择一种视频资料")
    return dict(bv=bv,parts=parts,subtitles=bool(subtitles),comment_pages=comment_pages,
        reply_pages=reply_pages,reply_roots=reply_roots,danmaku_segments=danmaku_segments)


def create_bilibili(bv,parts=(1,),subtitles=True,comment_pages=5,reply_pages=2,reply_roots=20,danmaku_segments=0):
    return new("bilibili",bili_spec(bv,parts,subtitles,comment_pages,
        reply_pages=reply_pages,reply_roots=reply_roots,danmaku_segments=danmaku_segments))


def batch_bilibili(lines,subtitles=True,comment_pages=5,reply_pages=2,reply_roots=20,danmaku_segments=0):
    refs,rejected=reader.batch_refs(lines,max_lines=2000)
    videos={}
    for bv,part in refs:
        videos.setdefault(bv,[]).append(part)
    specs=[bili_spec(bv,parts,subtitles,comment_pages,reply_pages,reply_roots,danmaku_segments)
           for bv,parts in videos.items()]
    jobs=[]
    with db.db() as c:
        c.execute("BEGIN IMMEDIATE")
        existing=dict(c.execute("""SELECT specification,max(id) FROM archive_jobs
            WHERE provider='bilibili' AND status IN ('pending','retry') GROUP BY specification"""))
        for spec in specs:
            current=existing.get(json.dumps(spec,ensure_ascii=False))
            job_id=current or insert(c,"bilibili",spec)
            jobs.append({"id":job_id,"bv":spec["bv"],"parts":spec["parts"],"reused":current is not None})
    return {"items":jobs,"invalid_lines":rejected}


def create_forum(site,topic,max_posts=5000):
    topic_url=forums.topic_base(site,topic)
    if not 1<=max_posts<=5000:
        raise ArchiveError("每次论坛归档最多 5000 层")
    return new("forum",dict(site=site,topic=topic,max_posts=max_posts,topic_url=topic_url))


def present(row):
    state=json.loads(row["state"])
    return dict(id=row["id"],provider=row["provider"],specification=json.loads(row["specification"]),
                status=row["status"],busy=row["lease_until"]>time.time(),updated=row["updated"],
                pending=len(state["pending"]),**{k:state[k] for k in
                ("counts","notes","finished_steps","last","error","coverage") if k in state})


def show(job_id):
    with db.db() as c:
        row=c.execute("SELECT * FROM archive_jobs WHERE id=?",(job_id,)).fetchone()
    if row is None:
        raise ArchiveError("找不到归档任务")
    return present(row)


def listing(limit=30):
    with db.db() as c:
        rows=c.execute("SELECT * FROM archive_jobs ORDER BY id DESC LIMIT ?",(max(1,min(limit,100)),)).fetchall()
    return {"items":[present(r) for r in rows]}


def count(state,name,result):
    totals=state["counts"].setdefault(name,{"received":0,"changed":0,"skipped":0})
    for key in totals:
        totals[key]+=result.get(key,0)


def note(state,message):
    if message not in state["notes"] and len(state["notes"])<50:
        state["notes"].append(message)


def forum_step(spec,state,unit):
    site,topic=spec["site"],spec["topic"]
    if spec.get("topic_url") and forums.topic_base(site,topic)!=spec["topic_url"]:
        raise ArchiveError("论坛地址已变化，请恢复原配置或另建任务")
    if unit["kind"]=="snapshot":
        snapshot=forums.topic_snapshot(site,topic)
        available=snapshot["ids"]
        selected=available[:spec["max_posts"]]
        state["title"]=snapshot["title"]
        state["coverage"]={"provider_posts":len(available),"selected_posts":len(selected)}
        if len(selected)<len(available):
            note(state,"达到本次论坛楼层上限")
        if selected:
            first=forums.read_posts(site,topic,state["title"],selected[:20],snapshot["posts"])
            count(state,"posts",first)
            state["pending"].extend({"kind":"posts","ids":selected[i:i+20]} for i in range(20,len(selected),20))
        return state["coverage"]
    result=forums.read_posts(site,topic,state["title"],unit["ids"])
    count(state,"posts",result)
    return result


def bili_snapshot(spec,state):
    raw=reader.call("video",{"bvid":spec["bv"]})
    if raw.get("bvid")!=spec["bv"] or not raw.get("aid"):
        raise ArchiveError("视频不可用")
    parts=raw.get("pages") or [{"page":1,"cid":raw.get("cid"),"duration":raw.get("duration")}]
    pages=[{k:p[k] for k in ("page","cid","part","duration") if k in p} for p in parts]
    known={p["page"] for p in pages if p.get("cid") and p.get("page")}
    selected=spec["parts"] or sorted(known)[:100]
    if not selected or not set(selected)<=known:
        raise ArchiveError("找不到指定的分 P")
    meta={k:raw[k] for k in ("bvid","aid","title","desc","duration","pubdate") if k in raw}
    meta["pages"]=pages
    info=reader.read(spec["bv"],selected[0],sections=[],metadata=meta)
    if info["status"]!="ok":
        raise ArchiveError(info.get("code","视频简介读取失败"))
    count(state,"metadata",info["metadata"])
    state["meta"]=meta
    state["coverage"]={"provider_parts":len(known),"selected_parts":selected}
    if not spec["parts"] and len(known)>len(selected):
        note(state,"已为前 100 个分 P 排队，后续分 P 可另建任务")
    todo=state["pending"]
    if spec["comment_pages"]:
        todo.append({"kind":"comments","part":selected[0],"page":1})
    for part in selected:
        if spec["subtitles"]:
            todo.append({"kind":"subtitles","part":part})
        if spec["danmaku_segments"]:
            todo.append({"kind":"danmaku","part":part,"segment":1})
    return state["coverage"]


def queue_comments(spec,state,unit,component):
    root=unit.get("root","")
    signature=component.get("page_signature","")
    if not signature:
        return
    if signature in unit.get("seen",[]):
        note(state,"平台返回了重复评论页，已结束该分页")
        return
    pending=state["pending"]
    if not root and spec["reply_pages"] and spec["reply_roots"]:
        roots=state.setdefault("roots",[])
        for row in sorted(component.get("threads",[]),key=lambda item:-(item.get("reply_count") or 0)):
            rid=row["rpid"]
            if row.get("reply_count",0) and rid.isdecimal() and rid not in roots:
                if len(roots)>=spec["reply_roots"]:
                    note(state,"达到楼中楼主题上限")
                    break
                roots.append(rid)
                pending.append({"kind":"comments","part":unit["part"],"root":rid,"page":1})
    page=unit["page"]
    provider=component.get("provider_page") or {}
    if provider.get("num") not in (None,page):
        note(state,"平台返回的评论页码与请求不一致")
        return
    total=provider.get("count")
    size=provider.get("size")
    if root and total is not None and size and page*size>=total:
        return
    cap=spec["reply_pages"] if root else spec["comment_pages"]
    if page>=cap:
        note(state,"达到指定的回复页数上限" if root else "达到指定的主评论页数上限")
        return
    pending.insert(0,dict(unit,page=page+1,seen=[*unit.get("seen",[]),signature]))


def bili_step(spec,state,unit):
    kind=unit["kind"]
    if kind=="snapshot":
        return bili_snapshot(spec,state)
    result=reader.read(spec["bv"],unit["part"],sections=[kind],page=unit.get("page",1),
        root=unit.get("root",""),segment=unit.get("segment",1),sort="time",metadata=state["meta"])
    component=result["components"].get(kind,{})
    if component.get("status") not in ("ok","empty"):
        raise ArchiveError(component.get("code",result.get("code","平台暂不可用")))
    count(state,"replies" if unit.get("root") else kind,component)
    if kind=="comments":
        queue_comments(spec,state,unit,component)
    elif kind=="danmaku":
        seconds=component.get("segment_seconds")
        duration=result.get("duration")
        current=unit["segment"]
        remaining=isinstance(seconds,(int,float)) and seconds>0 and isinstance(duration,(int,float)) and current*seconds<duration
        if remaining and current<spec["danmaku_segments"]:
            state["pending"].insert(0,dict(unit,segment=current+1))
        elif remaining:
            note(state,"达到指定的弹幕分段上限")
    return {k:component[k] for k in ("status","received","changed","page","root","segment") if k in component}


def claim(job_id):
    token=uuid4().hex
    now=int(time.time())
    with db.db() as c:
        c.execute("BEGIN IMMEDIATE")
        row=c.execute("SELECT * FROM archive_jobs WHERE id=?",(job_id,)).fetchone()
        if row is None:
            raise ArchiveError("找不到归档任务")
        if row["status"]=="done":
            return row,None
        if row["lease_until"]>now:
            raise ArchiveError("已有进程正在执行此任务")
        c.execute("UPDATE archive_jobs SET lease=?,lease_until=?,updated=? WHERE id=?",
                  (token,now+150,now,job_id))
    return row,token


def checkpoint(job_id,token,state,status):
    now=int(time.time())
    with db.db() as c:
        changed=c.execute("""UPDATE archive_jobs SET state=?,status=?,updated=?,lease_until=?
              WHERE id=? AND lease=?""",
              (json.dumps(state,ensure_ascii=False),status,now,now+150,job_id,token)).rowcount
    if not changed:
        raise ArchiveError("该归档任务已由另一个进程接管")


def run(job_id,steps=5):
    if not 1<=steps<=50:
        raise ArchiveError("每次推进 1–50 个步骤")
    row,token=claim(job_id)
    if token is None:
        return present(row)
    try:
        spec=json.loads(row["specification"])
        state=json.loads(row["state"])
        execute=forum_step if row["provider"]=="forum" else bili_step
        for index in range(steps):
            if not state["pending"]:
                break
            if index:
                time.sleep(1)
            unit=state["pending"][0]
            # Save the existing frontier if the request fails midway. Writes are idempotent.
            working=json.loads(json.dumps(state))
            working["pending"].pop(0)
            try:
                summary=execute(spec,working,unit)
            except (ValueError,reader.ReaderError,KeyError,TypeError) as err:
                state["error"]={"step":unit["kind"],"detail":str(err)[:140]}
                checkpoint(job_id,token,state,"retry")
                break
            state=working
            state.pop("error",None)
            state["finished_steps"]+=1
            state["last"]={"step":unit["kind"],"part":unit.get("part"),**summary}
            checkpoint(job_id,token,state,"pending" if state["pending"] else "done")
    finally:
        with db.db() as c:
            c.execute("UPDATE archive_jobs SET lease='',lease_until=0 WHERE id=? AND lease=?",(job_id,token))
    return show(job_id)


def run_pending(max_jobs=5,steps=5):
    if not 1<=max_jobs<=20 or not 1<=steps<=50:
        raise ArchiveError("每轮选 1–20 个任务，每个推进 1–50 个步骤")
    with db.db() as c:
        ids=[r[0] for r in c.execute("""SELECT id FROM archive_jobs WHERE status='pending'
             AND lease_until<=? ORDER BY updated,id LIMIT ?""",(int(time.time()),max_jobs))]
    results=[]
    for job_id in ids:
        if results:
            time.sleep(1)
        result=run(job_id,steps)
        results.append(result)
        if result["status"]=="retry":
            break
    return {"items":results,"status":"retry" if any(r["status"]=="retry" for r in results) else "ok"}

"""Offline Bilibili collection, synchronized timeline and comment navigation."""
import json
import math
import re
from urllib.parse import urlsplit,parse_qs
from defusedxml.ElementTree import iterparse
import store_db as s
import sources

BV=re.compile(r'BV[a-zA-Z0-9]{10}(?![a-zA-Z0-9])')
PART=re.compile(r'(?:^|[^a-zA-Z0-9])(?:[pP]|第)\s*([0-9]{1,4})(?:[集话分]|(?![a-zA-Z0-9]))')
TIMED=("transcript","asr","danmaku")

def video_id(raw):
    value=str(raw).strip()
    if not BV.fullmatch(value):
        raise ValueError("请填写完整的 12 位 BV 号")
    return value

def part_number(n):
    if not str(n).isdecimal() or not 1<=int(n)<=9999:
        raise ValueError("分 P 编号应在 1–9999 之间")
    return int(n)

def filename(path):
    match=BV.search(path.stem) or BV.search(path.parent.name)
    p=PART.search(path.stem) or PART.search(path.parent.name)
    return (match[0] if match else None,part_number(p[1]) if p else 1)

def url(bv,part=1,start=None):
    link=f"https://www.bilibili.com/video/{video_id(bv)}/"
    params=[]
    if part!=1:
        params.append("p="+str(part_number(part)))
    if start is not None:
        if not 0<=start<1e8:
            raise ValueError("无效的时间点")
        params.append("t="+str(int(start)))
    return link+("?"+"&".join(params) if params else "")

def queue(lines):
    """One ID or canonical URL per line, optionally followed by a title."""
    if len(lines)>500000 or len(lines.splitlines())>2000:
        raise ValueError("每批最多 2000 行、50 万字符")
    rows={}
    invalid=[]
    for no,line in enumerate(lines.splitlines(),1):
        if not line.strip():
            continue
        token,*title=line.strip().split(None,1)
        try:
            part=1
            if "://" in token:
                u=urlsplit(token)
                if u.hostname not in ("www.bilibili.com","m.bilibili.com","bilibili.com") or u.scheme not in ("https","http") or not u.path.startswith("/video/"):
                    raise ValueError()
                token=u.path[7:].strip("/")
                part=part_number(parse_qs(u.query).get("p",["1"])[0])
            bv=video_id(token)
            uid=f"bookmark:{bv}:{part}"
            rows[uid]=dict(source="bilibili",uid=uid,thread=bv,part=part,kind="bookmark",
                           title=title[0][:240] if title else bv,body="",url=url(bv,part))
        except ValueError:
            invalid.append(no)
    with s.db() as c:
        c.execute("BEGIN IMMEDIATE")
        for uid,row in rows.items():
            if row["title"]==row["thread"]:
                prev=c.execute("SELECT title FROM docs WHERE source='bilibili' AND uid=?",(uid,)).fetchone()
                if prev:
                    row["title"]=prev[0]
        changed=s.save(c,rows.values())
    return {"accepted":len(rows),"changed":changed,"invalid_lines":invalid}

def xml_records(path):
    bv,part=filename(path)
    if not bv:
        raise ValueError("请将 BV 号写入弹幕 XML 文件名或父文件夹名")
    with path.open("rb") as f:
        for _,node in iterparse(f,events=("end",),forbid_dtd=True):
            if node.tag=="d" and (node.text or "").strip():
                fields=node.get("p","").split(",")
                start=float(fields[0])
                if not math.isfinite(start) or start<0:
                    raise ValueError("弹幕时间无效")
                row_id=fields[7] if len(fields)>7 else ""
                key=row_id if row_id and row_id!="0" else sources.digest(str(start)+"|"+node.text)
                stamp=fields[4] if len(fields)>4 else ""
                yield dict(source="bilibili",thread=bv,part=part,uid=f"dm:{bv}:{part}:{key}",
                           title=path.stem,kind="danmaku",start=start,url=url(bv,part,start),
                           body=node.text.strip(),published=int(stamp) if stamp.isdigit() and len(stamp)<=11 else None)
            node.clear()

def catalog(q="",offset=0):
    where="source='bilibili' AND thread GLOB 'BV*' AND length(thread)=12"
    args=[]
    if q.strip():
        where+=" AND thread IN (SELECT thread FROM docs WHERE source='bilibili' AND instr(lower(thread||' '||title||' '||body),lower(?))>0)"
        args.append(q.strip())
    with s.db() as c:
        rows=c.execute(f"""SELECT thread AS bv,coalesce(
        max(CASE WHEN kind='video' THEN title END),
        max(CASE WHEN kind='snippet' THEN title END),
        max(CASE WHEN kind='bookmark' AND title!=thread THEN title END),
        min(CASE WHEN kind!='bookmark' THEN title END),thread) AS title,
        count(DISTINCT part) AS parts,sum(kind IN ('transcript','asr')) AS captions,
        sum(kind='comment') AS comments,sum(kind='danmaku') AS danmaku,
        max(updated) AS updated FROM docs WHERE {where} GROUP BY thread
        ORDER BY updated DESC,thread LIMIT 31 OFFSET ?""",(*args,max(0,offset))).fetchall()
    return {"items":[dict(r) for r in rows[:30]],"more":len(rows)>30}

def overview(bv):
    video_id(bv)
    with s.db() as c:
        entries=c.execute("""SELECT part,kind,count(*) AS n,max(coalesce(end,start)) AS last
            FROM docs WHERE source='bilibili' AND thread=? GROUP BY part,kind ORDER BY part""",(bv,))
        parts={}
        comments=0
        for r in entries:
            if r["kind"]=="comment":
                comments+=r["n"]
                continue
            p=parts.setdefault(r["part"],{"part":r["part"],"last":0,"url":url(bv,r["part"])})
            p[r["kind"]]=r["n"]
            p["last"]=max(p["last"],r["last"] or 0)
        if not parts and comments:
            parts[1]={"part":1,"url":url(bv),"last":0}
        peaks=c.execute("""SELECT part,cast(start/30 AS integer)*30 AS start,count(*) AS count
            FROM docs WHERE source='bilibili' AND thread=? AND kind='danmaku' AND start IS NOT NULL
            GROUP BY part,cast(start/30 AS integer) ORDER BY count DESC,part,start LIMIT 8""",(bv,))
        return {"bv":bv,"parts":list(parts.values()),"comments":comments,
                "peaks":[dict(r) for r in peaks]}

def evidence(bv,part=1,kind="timeline",q="",start=0,stop=None,offset=0,parent_id=None):
    """Timed records overlap [start,stop). Comments are global to a video."""
    video_id(bv)
    part_number(part)
    if not 0<=start<1e8 or (stop is not None and not start<stop<=1e8):
        raise ValueError("请检查起止时间，结束时间须晚于开始时间")
    filters=["d.source='bilibili'","d.thread=?"]
    args=[bv]
    order="d.start,d.id"
    fields="d.*"
    with s.db() as c:
        if kind=="comment":
            filters.append("d.kind='comment'")
            order="d.id"
            fields+=""",(SELECT count(*) FROM docs a WHERE a.source=d.source AND a.thread=d.thread
                         AND a.kind='comment' AND a.parent=d.uid) AS children,
                        (SELECT id FROM docs a WHERE a.source=d.source AND a.thread=d.thread
                         AND a.kind='comment' AND a.uid=d.parent) AS parent_id"""
            if parent_id is not None:
                p=c.execute("SELECT uid FROM docs WHERE source='bilibili' AND thread=? AND kind='comment' AND id=?",(bv,parent_id)).fetchone()
                if not p:
                    raise ValueError("找不到该视频的父评论")
                filters.append("d.parent=?")
                args.append(p[0])
            elif not q.strip():
                filters.append("""(d.parent='' OR NOT EXISTS(SELECT 1 FROM docs a WHERE a.source=d.source
                               AND a.thread=d.thread AND a.kind='comment' AND a.uid=d.parent))""")
        elif kind in (*TIMED,"timeline"):
            filters.extend(["d.part=?","d.kind IN ('transcript','asr','danmaku')","(d.start>=? OR d.end>?)"])
            args.extend([part,start,start])
            if kind!="timeline":
                filters.append("d.kind=?")
                args.append(kind)
            if stop is not None:
                filters.append("d.start<?")
                args.append(stop)
        else:
            raise ValueError("不支持的资料类型")
        for term in q.split():
            filters.append("instr(lower(d.body),lower(?))>0")
            args.append(term)
        sql="SELECT "+fields+" FROM docs d WHERE "+" AND ".join(filters)+" ORDER BY "+order+" LIMIT 41 OFFSET ?"
        rows=[dict(r) for r in c.execute(sql,(*args,max(0,offset)))]
        return {"items":rows[:40],"more":len(rows)>40}

def export_rows(bv):
    with s.db() as c:
        for r in c.execute("""SELECT * FROM docs WHERE source='bilibili' AND thread=?
                           ORDER BY part,start,id""",(video_id(bv),)):
            yield json.dumps(dict(r),ensure_ascii=False)+"\n"

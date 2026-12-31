"""Read-only QQ research adapters; import user-authorized exports into a local SQLite corpus.

The optional HTTP bridge speaks the documented OneBot/NapCat group-list and history
shapes. It never logs in, joins groups, sends messages, or retrieves unrelated chat data.
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import html
import json
import os
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler

MAX_FILE = 50_000_000
MAX_RESPONSE = 16_000_000


def group_id(value):
    value = str(value or "").strip()
    if not re.fullmatch(r"\d{5,20}", value):
        raise ValueError("QQ群号须为 5–20 位数字")
    return value


def digest(value):
    return hashlib.sha256(str(value).encode("utf-8")).hexdigest()


def text_and_reply(message):
    """Keep text and reply targets; represent non-text attachments without downloading."""
    if isinstance(message, str):
        parent = re.search(r"\[CQ:reply,id=([^,\]]+)\]", message)
        body = re.sub(r"\[CQ:reply,id=[^\]]+\]", "", message)
        body = re.sub(r"\[CQ:([^,\]]+)[^\]]*\]", lambda m: f"[{m[1]}]", body)
        return html.unescape(body).strip(), (parent[1] if parent else "")
    if not isinstance(message, list):
        return "", ""
    out=[]; parent=""
    for segment in message:
        if not isinstance(segment,dict): continue
        kind=segment.get("type"); data=segment.get("data") or {}
        if not isinstance(data,dict): continue
        if kind=="text": out.append(str(data.get("text") or ""))
        elif kind=="reply": parent=str(data.get("id") or "")
        elif kind=="at": out.append("[@成员]")
        elif kind in {"image","video","record","file","forward","json","xml","face"}: out.append(f"[{kind}]")
    return "".join(out).strip(), parent


def timestamp(value):
    if value is None or value=="": return None, ""
    if isinstance(value,(int,float)) or str(value).isdigit():
        x=float(value)
        if x>1e12: x/=1000
        if 0<=x<=4102444800:
            return int(x), dt.datetime.fromtimestamp(x,dt.timezone.utc).isoformat()
        raise ValueError("QQ 消息时间戳无效")
    label=str(value).strip()
    try:
        d=dt.datetime.fromisoformat(label.replace("Z","+00:00"))
        # Untimed-zone exports are interpreted as China local time, visibly retained.
        if d.tzinfo is None: d=d.replace(tzinfo=dt.timezone(dt.timedelta(hours=8)))
        return int(d.timestamp()),d.isoformat()
    except (ValueError,OverflowError):
        raise ValueError("QQ 消息时间格式无效；使用 Unix 秒、ISO 时间或 YYYY-MM-DD HH:MM:SS") from None


def normalize_message(raw, default_group="", default_name="", origin="import"):
    if not isinstance(raw,dict): raise ValueError("QQ 消息应为对象")
    if raw.get("message_type") not in (None,"","group"):
        raise ValueError("仅导入群消息，不能混入私聊")
    gid=group_id(raw.get("group_id") or default_group)
    if default_group and gid!=group_id(default_group): raise ValueError("消息群号与指定群号不一致")
    title=str(raw.get("group_name") or default_name or f"QQ群 {gid}")[:200]
    message=raw.get("message") if "message" in raw else raw.get("text",raw.get("body",raw.get("raw_message","")))
    body,parent=text_and_reply(message)
    parent=str(raw.get("reply_to") or raw.get("parent_id") or parent or "")
    stamp,label=timestamp(raw.get("timestamp",raw.get("time",raw.get("published"))))
    sender=raw.get("sender") or {}
    # Use a stable pseudonym rather than exposing personal QQ account IDs by default.
    sid=str((sender.get("user_id") if isinstance(sender,dict) else "") or raw.get("user_id") or raw.get("sender_id") or (sender if isinstance(sender,str) else ""))
    speaker="member-"+digest(gid+":"+sid)[:10] if sid else ""
    mid=str(raw.get("message_id") or raw.get("id") or "").strip()
    if not mid: mid="derived-"+digest(json.dumps([gid,stamp,sid,body],ensure_ascii=False))[:24]
    if len(mid)>200 or len(parent)>200 or len(body)>200_000: raise ValueError("QQ 消息大小超限")
    if not body: return None
    return dict(group_id=gid,group_name=title,message_id=mid,body=body,parent=parent,stamp=stamp,
                published=label,speaker=speaker,seq=str(raw.get("real_seq") or raw.get("message_seq") or ""),origin=origin)


class QQStore:
    def __init__(self,path): self.path=Path(path).expanduser().resolve()

    @contextmanager
    def db(self,create=False):
        if not create and not self.path.is_file(): raise ValueError("尚未导入 QQ 群聊天记录或同步授权接口")
        if create: self.path.parent.mkdir(parents=True,exist_ok=True)
        c=sqlite3.connect(self.path,timeout=20); c.row_factory=sqlite3.Row
        try:
            with c:
                if create:
                    c.executescript("""CREATE TABLE IF NOT EXISTS messages(
                      group_id TEXT NOT NULL,group_name TEXT NOT NULL,message_id TEXT NOT NULL,body TEXT NOT NULL,
                      parent TEXT NOT NULL,stamp INTEGER,published TEXT,speaker TEXT,seq TEXT,origin TEXT NOT NULL,
                      PRIMARY KEY(group_id,message_id));
                      CREATE INDEX IF NOT EXISTS qq_time ON messages(group_id,stamp,message_id);
                      CREATE TABLE IF NOT EXISTS imports(digest TEXT PRIMARY KEY,origin TEXT NOT NULL,count INTEGER NOT NULL);""")
                yield c
        finally: c.close()

    def add(self,messages,origin,default_group="",default_name="",key=""):
        if not isinstance(messages,list) or len(messages)>250_000: raise ValueError("单批 QQ 消息最多 250000 条")
        if default_group: default_group=group_id(default_group)
        inserted=0; skipped=0; gids=set(); ids=[]
        with self.db(True) as c:
            c.execute("BEGIN IMMEDIATE")
            if key and c.execute("SELECT 1 FROM imports WHERE digest=?",(key,)).fetchone():
                return {"received":len(messages),"inserted":0,"skipped":len(messages),"duplicate_file":True,"groups":[]}
            for raw in messages:
                r=normalize_message(raw,default_group,default_name,origin)
                if r is None: skipped+=1; continue
                gids.add(r["group_id"]); ids.append((r["group_id"],r["message_id"]))
                cur=c.execute("""INSERT OR IGNORE INTO messages(group_id,group_name,message_id,body,parent,stamp,published,speaker,seq,origin)
                              VALUES(:group_id,:group_name,:message_id,:body,:parent,:stamp,:published,:speaker,:seq,:origin)""",r)
                inserted+=cur.rowcount
                if not cur.rowcount: skipped+=1
            if key: c.execute("INSERT INTO imports VALUES(?,?,?)",(key,origin,len(messages)))
        return {"received":len(messages),"inserted":inserted,"skipped":skipped,"groups":sorted(gids),"ids":ids}

    def import_file(self,path,group="",group_name=""):
        file=Path(path).expanduser().resolve()
        if not file.is_file(): raise ValueError("QQ 导出文件不存在")
        if file.stat().st_size>MAX_FILE: raise ValueError("QQ 导出文件超过 50 MB，请分批导入")
        blob=file.read_bytes(); content=blob.decode("utf-8-sig"); ext=file.suffix.lower()
        if ext==".json":
            obj=json.loads(content)
            if isinstance(obj,dict):
                group=group or obj.get("group_id",""); group_name=group_name or obj.get("group_name","")
                data=obj.get("data",obj)
                records=data.get("messages") if isinstance(data,dict) else data
            else: records=obj
        elif ext==".jsonl": records=[json.loads(line) for line in content.splitlines() if line.strip()]
        elif ext==".csv": records=list(csv.DictReader(content.splitlines(keepends=True)))
        elif ext==".txt":
            # Documented portable plaintext format: timestamp<TAB>sender<TAB>text.
            records=[]
            for i,line in enumerate(content.splitlines(),1):
                if not line.strip(): continue
                fields=line.split("\t",2)
                if len(fields)!=3: raise ValueError(f"TXT 第 {i} 行须为 时间<TAB>成员<TAB>消息")
                records.append({"timestamp":fields[0],"sender_id":fields[1],"text":fields[2]})
        else: raise ValueError("QQ 导入支持 JSON、JSONL、CSV、制表符 TXT")
        if not isinstance(records,list): raise ValueError("QQ 导出须包含 messages 数组或逐条消息")
        key=digest(hashlib.sha256(blob).hexdigest()+":"+str(group))
        result=self.add(records,"file:"+file.name,str(group or ""),str(group_name or ""),key)
        result.pop("ids",None); result["file"]=file.name
        return result

    @staticmethod
    def evidence(row):
        r=dict(row); gid=r["group_id"]; mid=r["message_id"]
        return {"source":"qq","kind":"group_message","uid":f"qq:{gid}:{mid}","thread":gid,
                "title":r["group_name"],"body":r["body"],"url":"","parent":f"qq:{gid}:{r['parent']}" if r["parent"] else "",
                "published":r["published"] or None,"group_id":gid,"message_id":mid,"speaker":r["speaker"],"message_seq":r["seq"],
                "origin":r["origin"],"private_source":True}

    def groups(self):
        if not self.path.is_file(): return []
        with self.db() as c:
            return [dict(r) for r in c.execute("SELECT group_id,max(group_name) AS group_name,count(*) AS messages,min(stamp) AS oldest,max(stamp) AS newest FROM messages GROUP BY group_id ORDER BY messages DESC")]

    def search(self,query,group="",offset=0,limit=50):
        terms=query.split(); where=[]; params=[]
        if group: where.append("group_id=?"); params.append(group_id(group))
        for term in terms:
            where.append("(instr(lower(body),lower(?))>0 OR instr(lower(group_name),lower(?))>0)"); params.extend([term,term])
        sql="SELECT * FROM messages WHERE "+(" AND ".join(where) or "1")+" ORDER BY stamp DESC,message_id DESC LIMIT ? OFFSET ?"
        with self.db() as c:
            rows=list(c.execute(sql,(*params,limit+1,offset)))
        return {"scope":"authorized_qq_corpus","count":min(len(rows),limit),"more":len(rows)>limit},[self.evidence(r) for r in rows[:limit]]

    def context(self,group,mid,before=8,after=8):
        gid=group_id(group)
        with self.db() as c:
            hit=c.execute("SELECT * FROM messages WHERE group_id=? AND message_id=?",(gid,mid)).fetchone()
            if hit is None: raise ValueError("QQ 消息不存在于本地库")
            stamp=hit["stamp"] if hit["stamp"] is not None else -1
            older=list(c.execute("""SELECT * FROM messages WHERE group_id=? AND (coalesce(stamp,-1),message_id)<(?,?)
                              ORDER BY coalesce(stamp,-1) DESC,message_id DESC LIMIT ?""",(gid,stamp,mid,before)))
            newer=list(c.execute("""SELECT * FROM messages WHERE group_id=? AND (coalesce(stamp,-1),message_id)>(?,?)
                              ORDER BY coalesce(stamp,-1),message_id LIMIT ?""",(gid,stamp,mid,after)))
            selected=[*reversed(older),hit,*newer]
            # Explicit quoted targets and direct replies are useful even outside the window.
            related=list(c.execute("SELECT * FROM messages WHERE group_id=? AND (message_id=? OR parent=?) ORDER BY stamp LIMIT 100",(gid,hit["parent"],mid)))
            known={r["message_id"] for r in selected}
            selected.extend(r for r in related if r["message_id"] not in known)
        return {"scope":"qq_context","group_id":gid,"anchor":mid,"count":len(selected)},[self.evidence(r) for r in selected]

    def records(self,ids):
        with self.db() as c:
            rows=[]
            for gid,mid in dict.fromkeys(tuple(x) for x in ids):
                row=c.execute("SELECT * FROM messages WHERE group_id=? AND message_id=?",(gid,mid)).fetchone()
                if row: rows.append(self.evidence(row))
            return rows


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None


class QQBridge:
    """An explicitly configured local or HTTPS read-only bridge. No discovery of credentials."""
    def __init__(self,endpoint=None,token=None,timeout=15):
        self.endpoint=(endpoint or os.getenv("VINE_QQ_ENDPOINT","")).rstrip("/")
        self.token=token if token is not None else os.getenv("VINE_QQ_TOKEN","")
        self.timeout=timeout
        p=urlsplit(self.endpoint)
        if not p.hostname or p.username or p.password or p.query or p.fragment:
            raise ValueError("请配置 VINE_QQ_ENDPOINT 为已授权的 QQ HTTP 接口地址")
        if p.scheme!="https" and not (p.scheme=="http" and p.hostname in {"localhost","127.0.0.1","::1"}):
            raise ValueError("本机 QQ HTTP 接口使用 loopback；远程接口应使用 HTTPS")
        self.opener=build_opener(ProxyHandler({}),NoRedirect())

    def call(self,action,args):
        if action not in {"get_group_list","get_group_msg_history"}: raise ValueError("QQ 接口只允许读取群列表和群历史")
        headers={"Content-Type":"application/json","Accept":"application/json"}
        if self.token: headers["Authorization"]="Bearer "+self.token
        req=Request(self.endpoint+"/"+action,data=json.dumps(args).encode(),headers=headers,method="POST")
        try:
            with self.opener.open(req,timeout=self.timeout) as response:
                data=response.read(MAX_RESPONSE+1)
                if len(data)>MAX_RESPONSE: raise ValueError("QQ 接口响应过大")
        except HTTPError as exc: raise ValueError(f"QQ 接口 HTTP {exc.code}") from None
        except (URLError,OSError): raise ValueError("QQ 接口无法连接，请检查本机服务和权限") from None
        obj=json.loads(data)
        if not isinstance(obj,dict) or obj.get("status")!="ok" or obj.get("retcode",0)!=0: raise ValueError("QQ 接口拒绝请求或返回不兼容的数据")
        return obj.get("data")

    def groups(self):
        values=self.call("get_group_list",{})
        if not isinstance(values,list): raise ValueError("QQ 群列表格式不兼容")
        return [{"group_id":group_id(x.get("group_id")),"group_name":str(x.get("group_name") or ""),"member_count":x.get("member_count")} for x in values if isinstance(x,dict)]

    def history(self,group,count=50,cursor=""):
        gid=group_id(group)
        if type(count) is not int or not 1<=count<=100: raise ValueError("QQ 每页消息 1–100 条")
        args={"group_id":int(gid),"count":max(count,2) if cursor else count,"reverseOrder":True}
        if cursor:
            if not re.fullmatch(r"(?:\d{1,20}|-\d{1,19})",str(cursor)): raise ValueError("cursor 应取接口返回的 message_seq")
            args["message_seq"]=int(cursor)
        data=self.call("get_group_msg_history",args)
        messages=data.get("messages",[]) if isinstance(data,dict) else data
        if not isinstance(messages,list): raise ValueError("QQ 历史消息格式不兼容")
        if cursor and count==1:
            messages=[m for m in messages if str(m.get("message_seq") or m.get("message_id"))!=str(cursor)][:1]
        return messages


def older_cursor(messages, previous, count):
    """NapCat uses a short message ID as message_seq and real_seq for chronological order."""
    if len(messages)<count:
        return None
    sequenced=[m for m in messages if str(m.get("real_seq") or m.get("message_seq") or "").lstrip("-").isdigit()]
    if not sequenced:
        return None
    oldest=min(sequenced,key=lambda m: (int(m.get("real_seq") or m["message_seq"]),int(m.get("time") or 0)))
    cursor=str(oldest.get("message_seq") or oldest.get("message_id") or "")
    return cursor if cursor and cursor!=previous else None

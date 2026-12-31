"""SQLite is shared by the web server, command line and stdio tools."""
import os
import re
from functools import lru_cache
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent

DATA = Path(os.environ["CN_DATA"]).resolve()
INBOX = DATA / "inbox"
INBOX.mkdir(exist_ok=True, parents=True)

def searchable(source,body):
    if source=="appinn":
        return body.rsplit("原文：https://www.appinn.com/",1)[0]
    return body

@lru_cache(maxsize=128)
def short_term(term):
    return re.compile(r"(?<![a-zA-Z0-9])"+re.escape(term)+r"(?![a-zA-Z0-9])",re.I|re.ASCII)

def locate(value,term):
    if len(term)<=2 and term.isascii() and term.isalpha():
        hit=short_term(term).search(value)
        return hit.start() if hit else -1
    return value.lower().find(term.lower())

def contains(source,title,body,term):
    return int(locate(title,term)>=0 or locate(searchable(source,body),term)>=0)

@contextmanager
def db():
    c = sqlite3.connect(DATA / "research.db", timeout=20)
    c.row_factory = sqlite3.Row
    c.create_function("doc_contains",4,contains,deterministic=True)
    try:
        c.execute("PRAGMA foreign_keys=ON")
        with c:
            yield c
    finally:
        c.close()

def init():
    with db() as c:
        c.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS docs(
          id INTEGER PRIMARY KEY, source TEXT, uid TEXT, title TEXT, body TEXT,
          url TEXT, kind TEXT, thread TEXT, parent TEXT, start REAL, end REAL,
          published INTEGER, updated INTEGER, UNIQUE(source,uid));
        CREATE INDEX IF NOT EXISTS recent ON docs(updated DESC,id DESC);
        CREATE INDEX IF NOT EXISTS topics ON docs(source,thread,kind,start);
        CREATE VIRTUAL TABLE IF NOT EXISTS idx USING fts5(title,body,content='docs',content_rowid='id',tokenize='trigram');
        CREATE TRIGGER IF NOT EXISTS add_doc AFTER INSERT ON docs BEGIN
          INSERT INTO idx(rowid,title,body) VALUES(new.id,new.title,new.body);
        END;
        CREATE TRIGGER IF NOT EXISTS edit_doc AFTER UPDATE ON docs BEGIN
          INSERT INTO idx(idx,rowid,title,body) VALUES('delete',old.id,old.title,old.body);
          INSERT INTO idx(rowid,title,body) VALUES(new.id,new.title,new.body);
        END;
        CREATE TRIGGER IF NOT EXISTS drop_doc AFTER DELETE ON docs BEGIN
          INSERT INTO idx(idx,rowid,title,body) VALUES('delete',old.id,old.title,old.body);
        END;
        CREATE TABLE IF NOT EXISTS watches(
          id INTEGER PRIMARY KEY, query TEXT UNIQUE, minutes INTEGER, due INTEGER, last INTEGER DEFAULT 0,
          status TEXT DEFAULT '等待首轮采集');
        CREATE TABLE IF NOT EXISTS hits(
          id INTEGER PRIMARY KEY AUTOINCREMENT, wid INTEGER REFERENCES watches ON DELETE CASCADE,
          doc INTEGER REFERENCES docs ON DELETE CASCADE, created INTEGER, UNIQUE(wid,doc));
        CREATE TABLE IF NOT EXISTS files(path TEXT PRIMARY KEY, digest TEXT, rows INTEGER);
        CREATE TABLE IF NOT EXISTS runs(source TEXT PRIMARY KEY, last INTEGER, detail TEXT);
        CREATE TABLE IF NOT EXISTS reports(
          id INTEGER PRIMARY KEY AUTOINCREMENT, query TEXT NOT NULL, created INTEGER NOT NULL,
          wid INTEGER, matched INTEGER, payload TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS by_watch ON reports(wid,id);
        CREATE TABLE IF NOT EXISTS archive_jobs(
          id INTEGER PRIMARY KEY AUTOINCREMENT, provider TEXT NOT NULL,
          specification TEXT NOT NULL, state TEXT NOT NULL, status TEXT NOT NULL,
          lease TEXT NOT NULL DEFAULT '', lease_until INTEGER NOT NULL DEFAULT 0,
          updated INTEGER NOT NULL);
        """)
        c.execute("BEGIN IMMEDIATE")
        if "part" not in {r[1] for r in c.execute("PRAGMA table_info(docs)")}:
            c.execute("ALTER TABLE docs ADD COLUMN part INTEGER NOT NULL DEFAULT 1")
        c.execute("CREATE INDEX IF NOT EXISTS timeline ON docs(source,thread,part,start,id)")
        c.execute("CREATE INDEX IF NOT EXISTS children ON docs(source,thread,parent)")
init()

def save(c, rows):
    # rowcount excludes auxiliary writes performed by FTS triggers.
    n = 0
    for d in rows:
        if not d.get("uid") or not d.get("source"):
            raise ValueError("缺少来源或内容 ID")
        vals = [str(d.get(k) or "") for k in ("source","uid","title","body","url","kind","thread","parent")]
        cur = c.execute("""INSERT INTO docs(source,uid,title,body,url,kind,thread,parent,start,end,published,updated,part)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT(source,uid) DO UPDATE SET
        title=excluded.title,body=excluded.body,url=excluded.url,kind=excluded.kind,thread=excluded.thread,
        parent=excluded.parent,start=excluded.start,end=excluded.end,published=excluded.published,updated=excluded.updated,part=excluded.part
        WHERE (title,body,url,kind,thread,parent,start,end,published,part) IS NOT
        (excluded.title,excluded.body,excluded.url,excluded.kind,excluded.thread,excluded.parent,
        excluded.start,excluded.end,excluded.published,excluded.part)""",
        (*vals,d.get("start"),d.get("end"),d.get("published"),int(time.time()),d.get("part",1)))
        n += cur.rowcount
    return n

def search(q="",source="",kind="",offset=0,limit=25,thread="",wid=0,after=0):
    where, args = [], []
    fields = "d.*"
    tables = "docs d"
    order = "d.updated DESC,d.id DESC"
    if wid:
        tables += " JOIN hits h ON h.doc=d.id"
        where.append("h.wid=? AND h.id>?")
        args += [wid,after]
        fields += ",h.id AS cursor,h.created AS matched"
        order = "h.id"
    elif thread:
        order = "d.part,d.start,d.id"
    if kind=="topics":
        where.append("d.kind IN ('post','feed','article','snippet','answer_summary','video')")
        kind=""
    for name,val in (("source",source),("kind",kind),("thread",thread)):
        if val:
            where.append("d."+name+"=?")
            args.append(val)
    for term in q.strip().split():
        if len(term)>=3:
            where.append("d.id IN (SELECT rowid FROM idx WHERE idx MATCH ?)")
            args.append('"'+term.replace('"','""')+'"')
        else:
            where.append("doc_contains(d.source,d.title,d.body,?)=1")
            args.append(term)
    sql = f"SELECT {fields} FROM {tables} WHERE "+(" AND ".join(where) or "1")
    limit = max(1,min(limit,100))
    with db() as c:
        rows = [dict(x) for x in c.execute(sql+" ORDER BY "+order+" LIMIT ? OFFSET ?",[*args,limit+1,max(0,offset)])]
    for r in rows:
        if len(r["body"]) > 550:
            i = max(0,locate(r["body"],(q.split() or [""])[0])-80)
            r["body"] = ("…" if i else "") + r["body"][i:i+550]+"…"
            r["truncated"] = True
    return {"items":rows[:limit],"more":len(rows)>limit}

def read(doc_id):
    with db() as c:
        r = c.execute("SELECT * FROM docs WHERE id=?",(doc_id,)).fetchone()
        return dict(r) if r else {}

def watch(query,minutes):
    query = " ".join(query.split())
    if not 1<=len(query)<=100 or not 10<=minutes<=43200:
        raise ValueError("请输入 1–100 字的关键词和 10–43200 分钟的间隔")
    with db() as c:
        return c.execute("""INSERT INTO watches(query,minutes,due) VALUES(?,?,0)
          ON CONFLICT(query) DO UPDATE SET minutes=excluded.minutes,due=0 RETURNING id""",
          (query,minutes)).fetchone()[0]

def match(wid,detail):
    now=int(time.time())
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        w=c.execute("SELECT * FROM watches WHERE id=?",(wid,)).fetchone()
        if not w:
            return 0
        terms=w["query"].split()
        cond=" AND ".join(["doc_contains(source,title,body,?)=1"]*len(terms))
        n=c.execute(f"""INSERT OR IGNORE INTO hits(wid,doc,created)
            SELECT ?,id,? FROM docs WHERE updated>=? AND {cond} ORDER BY id""",
            (wid,now,max(0,w["last"]-2),*terms)).rowcount
        c.execute("UPDATE watches SET due=?,last=?,status=? WHERE id=?",
                  (now+w["minutes"]*60,now,f"新增 {n} 条 · {detail}",wid))
    return n

def status():
    with db() as c:
        return {"counts":dict(c.execute("SELECT source,count(*) FROM docs GROUP BY source")),
                "runs":[dict(r) for r in c.execute("SELECT * FROM runs")],
                "watches":[dict(r) for r in c.execute("""SELECT w.*,count(h.id) AS hits FROM watches w
                  LEFT JOIN hits h ON h.wid=w.id GROUP BY w.id ORDER BY w.id DESC""")]}

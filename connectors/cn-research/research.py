"""Local extractive research reports. Snapshots retain short evidence with stable document IDs."""
import json
import re
import time
from collections import Counter,defaultdict,deque
from datetime import datetime
from functools import lru_cache
from urllib.parse import quote
import sources
import store_db as s

KINDS={"feed":"订阅","comment":"评论","post":"主帖","snippet":"搜索摘要","selected":"精选评论","video":"视频简介",
       "article":"文章","transcript":"字幕","asr":"机器转写","danmaku":"弹幕",
       "answer_summary":"回答摘要","bookmark":"仅链接"}
STOP=set("可以 这个 我们 他们 本文 已经 什么 通过 能够 这样 一个 一些 进行 目前 现在 如何 可能 所有 其中 时间 相关 需要 这些 还是 使用 没有 就是 但是 自己 不是 以及 时候 这次 因为 开始 大家 一下 还有 今天 目前 内容 来自 如果 产品 更多 其他 全部 目前 图片 用户 起来 工作 方面 非常 支持 发布 看到 一直 做到 知道 之后 情况 发现 什么样 一种 其实 https http www com cn html jpg png 文章 链接 视频 来源 编辑 关于 今年 消息 之家 科技".split())
CAP=600
DATE_FMT="%Y-%m-%d %H:%M"

@lru_cache(maxsize=1)
def segmenter():
    import warnings
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore",message="pkg_resources is deprecated as an API.*",category=UserWarning)
        import jieba
    jieba.setLogLevel(40)
    engine=jieba.Tokenizer()
    engine.tmp_dir=str(s.DATA)
    engine.cache_file="jieba.cache"
    engine.initialize()
    return engine

def get_terms(query):
    terms=list(dict.fromkeys(query.lower().split()))
    if not terms or len(query)>100 or "\x00" in query:
        raise ValueError("请输入关键词，总长不超过 100 字")
    return terms

def select(query,days,scope,wid):
    terms=get_terms(query)
    if not 0<=days<=3650 or any(k not in sources.LABELS for k in scope):
        raise ValueError("时间或来源筛选无效")
    filters=["1"]
    args=[]
    tables="docs d"
    order="d.updated DESC,d.id DESC"
    if wid:
        tables+=" JOIN hits h ON h.doc=d.id"
        filters.append("h.wid=?")
        args.append(wid)
        order="h.id DESC"
    if days:
        filters.append("d.updated>=?")
        args.append(int(time.time())-days*86400)
    if scope:
        filters.append("d.source IN ("+",".join("?" for _ in scope)+")")
        args+=list(scope)
    for term in terms:
        if len(term)<3:
            filters.append("doc_contains(d.source,d.title,d.body,?)=1")
            args.append(term)
        else:
            filters.append("d.id IN (SELECT rowid FROM idx WHERE idx MATCH ?)")
            args.append('"'+term.replace('"','""')+'"')
    sql=" FROM "+tables+" WHERE "+" AND ".join(filters)
    with s.db() as c:
        c.execute("BEGIN")
        totals=dict(c.execute("SELECT d.source,count(*)"+sql+" GROUP BY d.source",args))
        rows=[dict(r) for r in c.execute("SELECT d.*"+sql+" ORDER BY "+order+" LIMIT ?",[*args,CAP])]
    return totals,rows

def excerpt(body,terms):
    value=" ".join(body.split())
    # Prefer a single readable excerpt that contains several distinct query words.
    positions=[]
    for term in terms:
        pattern=s.short_term(term) if term.isascii() and term.isalpha() and len(term)<=2 else re.compile(re.escape(term),re.I)
        for i,hit in enumerate(pattern.finditer(value)):
            if i>=25:
                break
            positions.append((hit.start(),term))
    positions.sort()
    left,best=0,0
    for i,(at,_) in enumerate(positions):
        seen=set()
        for nxt,term in positions[i:]:
            if nxt-at>118:
                break
            seen.add(term)
            if len(seen)>best:
                best=len(seen)
                left=max(0,at-35)
        if best==len(terms):
            break
    return ("…" if left else "")+value[left:left+175]+("…" if left+175<len(value) else "")

def themes(items,terms):
    """Count phrases once per discussion, never once per repeated comment."""
    counts=Counter()
    refs=defaultdict(list)
    names={}
    if len(items)<2:
        return []
    cut=segmenter().cut
    for r in items:
        seen=set()
        for word in cut(re.sub(r"https?://\S+"," ",r["title"]+" "+r["body"]),HMM=False):
            k=word.lower().strip()
            if not re.fullmatch(r"[\u4e00-\u9fff]{2,10}|[a-z][a-z0-9.+-]{1,20}",k):
                continue
            if k in STOP or k in terms or k in seen:
                continue
            seen.add(k)
            names.setdefault(k,word)
            refs[k].append(r["id"])
            counts[k]+=1
    return [dict(term=names[t],count=n,refs=refs[t]) for t,n in counts.most_common(8) if n>=2]

def analyze(query,days=0,scope=(),wid=None,runs=None):
    query=" ".join(query.split())
    terms=get_terms(query)
    totals,rows=select(query,days,scope,wid)
    groups={}
    kinds=Counter()
    for x in rows:
        x["body"]=s.searchable(x["source"],x["body"])
        kinds[x["kind"]]+=1
        key=(x["source"],x["thread"] or x["uid"])
        unit=groups.setdefault(key,{"n":0,"score":-1})
        unit["n"]+=1
        score=(10 if x["body"] else 0)+sum(3 for t in terms if s.locate(x["body"],t)>=0)
        score+=sum(2 for t in terms if s.locate(x["title"],t)>=0)
        if x["kind"] in ("article","feed","post","transcript"):
            score+=1
        if score>unit["score"]:
            unit.update(score=score,doc=x)
    buckets=defaultdict(deque)
    for g in sorted(groups.values(),key=lambda z:-z["score"]):
        x=g["doc"]
        buckets[x["source"]].append({"id":x["id"],"source":x["source"],"kind":x["kind"],
            "title":x["title"][:160] or x["thread"] or "无标题","body":excerpt(x["body"],terms),
            "url":x["url"],"published":x["published"],"updated":x["updated"],"thread":x["thread"],
            "part":x["part"],"start":x["start"],"records":g["n"]})
    items=[]
    while len(items)<24 and any(buckets.values()):
        for bucket in buckets.values():
            if bucket and len(items)<24:
                items.append(bucket.popleft())
    topics=themes(items,terms)
    matched=sum(totals.values())
    lead=f"从 {len(totals)} 个来源找到 {matched} 条记录。"
    if not matched:
        lead="没有匹配记录。可减少关键词、放宽时间范围，或先刷新订阅。"
    else:
        if matched>CAP:
            lead+=f"按时间取最近 {len(rows)} 条。"
        lead+=f"按讨论串归为 {len(groups)} 个主题。"
        if len(items)<len(groups):
            lead+=f"选取 {len(items)} 个主题展示。" 
        if topics:
            lead+="多个主题提到"+ "、".join(f"「{t['term']}」" for t in topics[:3])+"。"
    notes=["按来源与讨论串归组。不同平台可能转载同一内容，条目数不代表独立人数。"]
    if len(terms)>1:
        notes.append("多个关键词可出现在同一记录的不同段落，摘录仅展示局部。")
    if kinds["bookmark"] or kinds["snippet"] or kinds["answer_summary"]:
        notes.append("链接和摘要只用于定位原文，不能据此推断全文或观众意见。")
    if kinds["asr"]:
        notes.append("转写内容可能有误，引用前请回听原片。")
    data=dict(query=query,days=days,scope=list(scope),created=int(time.time()),wid=wid,
              matched=matched,examined=len(rows),groups=len(groups),counts=totals,kinds=dict(kinds),
              items=items,topics=topics,lead=lead,notes=notes,runs=runs or [])
    with s.db() as c:
        data["id"]=c.execute("INSERT INTO reports(query,created,wid,matched,payload) VALUES(?,?,?,?,?)",
            (query,data["created"],wid,matched,json.dumps(data,ensure_ascii=False))).lastrowid
    return data

def discovery(query):
    from urllib.parse import urlencode
    query=" ".join(query.split())
    get_terms(query)
    roots={"zhihu":"zhihu.com","tieba":"tieba.baidu.com/p/","bilibili":"bilibili.com/video/"}
    return [dict(source=k,query="site:"+domain+" "+query,
                 url="https://www.baidu.com/s?"+urlencode({"wd":"site:"+domain+" "+query}))
            for k,domain in roots.items()]

def run(query,days=0,scope=(),refresh=False,online=()):
    query=" ".join(query.split())
    get_terms(query)
    if not 0<=days<=3650 or any(k not in sources.LABELS for k in scope):
        raise ValueError("时间或来源筛选无效")
    if any(k not in ("zhihu","bilibili","tieba") or (scope and k not in scope) for k in online):
        raise ValueError("在线来源应在本次调研范围内")
    runs=sources.refresh() if refresh else []
    for source in dict.fromkeys(online):
        r=sources.refresh(query,source)[0]
        runs.append({k:v for k,v in r.items() if k!="items"})
    return analyze(query,days,scope,runs=runs)

def monitor(wid):
    with s.db() as c:
        r=c.execute("SELECT query FROM watches WHERE id=?",(wid,)).fetchone()
    if r:
        return analyze(r["query"],wid=wid)

def history(offset=0):
    with s.db() as c:
        return [dict(r) for r in c.execute("SELECT id,query,created,wid,matched FROM reports ORDER BY id DESC LIMIT 30 OFFSET ?",(max(0,offset),))]

def read(rid):
    with s.db() as c:
        row=c.execute("SELECT payload FROM reports WHERE id=?",(rid,)).fetchone()
    if not row:
        raise ValueError("报告不存在")
    return dict(json.loads(row[0]),id=rid)

def safe(text):
    return re.sub(r'([\\\x60*_{}\[\]<>#|!~])',r'\\\1'," ".join(str(text).split()))

def markdown(r):
    lines=["# "+safe(r["query"])+" · 资料简报","",
           datetime.fromtimestamp(r["created"]).strftime(DATE_FMT)+" · "+
           (f"近 {r['days']} 天入库或更新" if r["days"] else "全部时间")+" · 报告 "+str(r["id"]),
           "",r["lead"],"","## 来源分布",""]
    for k,n in r["counts"].items():
        lines.append(f"- {sources.LABELS[k]}　{n} 条")
    if r["runs"]:
        lines+=["","## 本轮采集",""]
        for item in r["runs"]:
            lines.append("- "+sources.LABELS[item["source"]]+"　"+("成功" if item["ok"] else "失败")+"　"+safe(item["detail"]))
    if r["topics"]:
        lines+=["","## 代表条目共现词",""]
        for item in r["topics"]:
            lines.append(f"- {safe(item['term'])}　{item['count']} 个主题　"+ "、".join("#"+str(i) for i in item["refs"]))
    lines+=["","## 证据摘录",""]
    for item in r["items"]:
        lines+=["### "+safe(item["title"]),"",sources.LABELS[item["source"]]+" · "+KINDS.get(item["kind"],"记录")+" · 本地 #"+str(item["id"])]
        if item["body"]:
            lines+=["","> "+safe(item["body"])]
        if re.match("^https?://",item["url"]):
            lines+=["","[来源链接]("+quote(item["url"],safe=":/?#&=+%,@;~-_")+")"]
        lines+=[""]
    return "\n".join(lines+["## 范围说明","",*r["notes"],""])

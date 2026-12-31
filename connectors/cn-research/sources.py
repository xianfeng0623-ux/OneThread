"""Explicit domestic sources. Search snippets never masquerade as transcripts."""
import calendar
import hashlib
import html
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit
import feedparser
import httpx
import store_db as s

FEEDS = {"v2ex":"https://www.v2ex.com/index.xml","ithome":"https://www.ithome.com/rss/",
         "sspai":"https://sspai.com/feed"}
FEEDS.update({"infoq":"https://www.infoq.cn/feed","cnblogs":"https://feed.cnblogs.com/blog/sitehome/rss",
              "ifanr":"https://www.ifanr.com/feed","appinn":"https://www.appinn.com/feed/"})
DOMAINS = {"bilibili":"www.bilibili.com","tieba":"tieba.baidu.com"}
LABELS = {"infoq":"InfoQ 中文站","cnblogs":"博客园","ifanr":"爱范儿","appinn":"小众软件","v2ex":"V2EX","ithome":"IT之家","sspai":"少数派","zhihu":"知乎",
          "bilibili":"哔哩哔哩","tieba":"百度贴吧","local":"本地资料","forum":"其他论坛"}

def keys():
    return {"zhihu":bool(os.getenv("ZHIHU_SECRET")),"bocha":bool(os.getenv("BOCHA_KEY"))}

def plain(value):
    return html.unescape(re.sub(r"<[^>]+>"," ",value or "")).strip()

def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()[:24]

def feed(source):
    r=httpx.get(FEEDS[source],timeout=10,follow_redirects=True)
    r.raise_for_status()
    parsed=feedparser.parse(r.content)
    if not parsed.entries:
        raise ValueError("订阅源暂未返回条目")
    for item in parsed.entries:
        url=item.get("link","")
        if not url.startswith(("https://","http://")):
            continue
        pub=item.get("published_parsed") or item.get("updated_parsed")
        body=(item.get("content") or [{}])[0].get("value") or item.get("summary","")
        thread=urlsplit(url).path.rstrip("/").split("/")[-1] if source=="v2ex" else ""
        yield dict(source=source,uid=thread or digest(item.get("id") or url),url=url,thread=thread,
                   title=plain(item.get("title")),body=plain(body),kind="feed",
                   published=calendar.timegm(pub) if pub else None)

def replies(topic:int):
    if topic<=0:
        raise ValueError("话题编号应为正整数")
    with s.db() as c:
        parent=c.execute("SELECT title,url FROM docs WHERE source='v2ex' AND uid=? AND kind='feed'",(str(topic),)).fetchone()
    if not parent:
        raise ValueError("请先同步该主题")
    r=httpx.get("https://www.v2ex.com/api/replies/show.json",params={"topic_id":topic},timeout=12)
    r.raise_for_status()
    items=r.json()
    if not isinstance(items,list):
        raise ValueError("论坛没有返回回复列表")
    with s.db() as c:
        return s.save(c,(dict(source="v2ex",uid="reply:"+str(i["id"]),kind="comment",
                  parent=str(topic),thread=str(topic),title=parent["title"],url=parent["url"].split("#")[0],
                  body=i["content"],published=i["created"]) for i in items))

def zh_request(method,params):
    secret=os.getenv("ZHIHU_SECRET")
    if not secret:
        raise ValueError("未配置 ZHIHU_SECRET")
    r=httpx.get("https://developer.zhihu.com/api/v1/content/"+method,
        headers={"Authorization":"Bearer "+secret,"X-Request-Timestamp":str(int(time.time())),
                 "Content-Type":"application/json"},params=params,timeout=15)
    r.raise_for_status()
    data=r.json()
    if data.get("Code")!=0:
        raise ValueError("知乎接口返回错误，请核对权限、额度或参数")
    return data["Data"]

def zhihu(q):
    for i in zh_request("zhihu_search",{"Query":q,"Count":10})["Items"]:
        uid=str(i["ContentType"])+":"+str(i["ContentID"])
        question=re.search(r"/question/(\d+)",i["Url"])
        base=dict(source="zhihu",title=plain(i["Title"]),url=i["Url"],
                  thread="question:"+question[1] if question else uid)
        yield dict(**base,uid=uid,body=plain(i["ContentText"]),kind="snippet",published=i.get("CreateTime"))
        for v in i.get("CommentInfoList") or []:
            yield dict(**base,uid=uid+":"+digest(v["Content"]),body=plain(v["Content"]),
                       kind="selected",parent=uid)

def discover(source,q):
    key=os.getenv("BOCHA_KEY")
    if not key:
        raise ValueError("未配置 BOCHA_KEY")
    domain=DOMAINS[source]
    r=httpx.post("https://api.bochaai.com/v1/web-search",
        headers={"Authorization":"Bearer "+key},
        json={"query":q+" site:"+domain,"include":domain,"count":20,"summary":False},timeout=18)
    r.raise_for_status()
    data=r.json()
    if data.get("code") not in (200,"200",0):
        raise ValueError("博查接口返回错误，请核对权限、额度或参数")
    for i in data["data"]["webPages"]["value"]:
        url=urlsplit(i["url"])
        if url.hostname!=domain or url.scheme not in ("http","https"):
            continue
        pattern=r"/video/(BV[0-9a-zA-Z]+|av\d+)" if source=="bilibili" else r"/p/(\d+)"
        m=re.fullmatch(pattern+"/?",url.path)
        if m:
            yield dict(source=source,uid="link:"+m[1],title=i["name"],body=i.get("snippet",""),
                       thread=m[1],url="https://"+domain+url.path,kind="snippet")

def guarded(name,fn):
    try:
        rows=list(fn())
        with s.db() as c:
            n=s.save(c,rows)
            ids=[c.execute("SELECT id FROM docs WHERE source=? AND uid=?",(name,r["uid"])).fetchone()[0]
                 for r in rows] if name not in FEEDS else []
        result=dict(source=name,ok=True,received=len(rows),changed=n,detail=f"返回 {len(rows)} 条，写入 {n} 条")
        if name not in FEEDS:
            result["items"]=[s.read(i) for i in dict.fromkeys(ids)]
    except Exception as exc:
        if isinstance(exc,httpx.HTTPStatusError):
            msg=f"HTTP {exc.response.status_code}"
        elif type(exc) is ValueError:
            msg=str(exc)[:130]
        else:
            msg=type(exc).__name__
        result=dict(source=name,ok=False,detail=msg)
    with s.db() as c:
        c.execute("INSERT OR REPLACE INTO runs VALUES(?,?,?)",(name,int(time.time()),result["detail"]))
    return result

def refresh(q="",online=""):
    if online:
        if not q.strip() or len(q)>100:
            raise ValueError("在线搜索需要 1–100 字关键词")
        if online not in ("zhihu",*DOMAINS):
            raise ValueError("无此来源")
        return [guarded(online,lambda:zhihu(q) if online=="zhihu" else discover(online,q))]
    with ThreadPoolExecutor(max_workers=5) as pool:
        return list(pool.map(lambda src:guarded(src,lambda:feed(src)),FEEDS))

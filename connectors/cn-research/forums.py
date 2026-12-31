"""Read configured public Discourse, Flarum and RSS sources."""
import calendar
from datetime import datetime
from html.parser import HTMLParser
import json
import re
from urllib.parse import urljoin, urlsplit
import feedparser
import httpx
import sources
import store_db as db


class ForumError(ValueError):
    pass


class VisibleText(HTMLParser):
    """Extract text, skipping script, style, and explicitly hidden template blocks."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = []

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "template"}:
            self.hidden.append(tag)

    def handle_endtag(self, tag):
        if self.hidden and tag == self.hidden[-1]:
            self.hidden.pop()
        if not self.hidden and tag in {"p", "div", "li", "br", "blockquote", "pre"}:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def plain_html(text):
    parser = VisibleText()
    parser.feed(text or "")
    return "".join(parser.parts).strip()


def settings():
    path = db.ROOT / "connectors" / "forums.local.json"
    base = json.loads((path.parent / "forums.json").read_text(encoding="utf-8"))
    if path.is_file():
        base.update(json.loads(path.read_text(encoding="utf-8-sig")))
    for name, source in base.items():
        url = urlsplit(source["url"])
        if not re.fullmatch(r"[a-z0-9_-]{1,50}", name) or url.scheme != "https" or not url.hostname:
            raise ForumError("论坛配置中的编号或 HTTPS URL 无效")
        if url.username or url.password or url.fragment or source["engine"] not in ("rss", "discourse","flarum"):
            raise ForumError("论坛配置中的网址或引擎无效")
        if source["engine"] != "rss" and url.query:
            raise ForumError("论坛 API 配置应使用论坛根地址")
    return base


def get(url, *, params=None):
    try:
        with httpx.stream("GET", url, params=params, timeout=15, follow_redirects=False) as res:
            res.raise_for_status()
            buffer = bytearray()
            for chunk in res.iter_bytes():
                buffer.extend(chunk)
                if len(buffer) > 12_000_000:
                    raise ForumError("论坛响应超过 12 MB")
            return bytes(buffer)
    except httpx.HTTPStatusError as exc:
        raise ForumError(f"论坛返回 HTTP {exc.response.status_code}") from None
    except httpx.HTTPError:
        raise ForumError("论坛网络请求失败") from None


def info(name):
    site = settings().get(name)
    if site is None:
        raise ForumError("未配置该论坛")
    return site


def save(rows):
    with db.db() as c:
        changed = db.save(c, rows)
    return changed


def timestamp(value):
    if not value:
        return None
    try:
        return int(datetime.fromisoformat(value).timestamp())
    except (ValueError, TypeError):
        return None


def flarum_discussions(name,root,page,query=""):
    params={"page[limit]":20,"page[offset]":page*20}
    if query:
        params["filter[q]"]=query
    payload=json.loads(get(root+"/api/discussions",params=params))
    rows=[]
    for item in payload["data"]:
        topic=int(item["id"])
        x=item["attributes"]
        group=f"{name}:{topic}"
        rows.append(dict(source="forum",uid=group+":listing",thread=group,kind="snippet",
            url=f"{root}/d/{topic}",title=x["title"],
            body=plain_html(x.get("firstPostExcerpt") or x.get("synopsisExcerpt")),
            published=timestamp(x.get("createdAt"))))
    return rows, bool((payload.get("links") or {}).get("next"))


def list_result(name,rows,next_page):
    return dict(forum=name,received=len(rows),changed=save(rows),next_page=next_page,
        items=[{k:row[k] for k in ("thread","title","url","kind")} for row in rows])


def listing(name, page=0):
    site = info(name)
    if not 0 <= page <= 100:
        raise ForumError("论坛页码需在 0–100 之间")
    root = site["url"].rstrip("/")
    rows = []
    if site["engine"] == "rss":
        if page:
            raise ForumError("此 RSS 源只提供最新一批条目")
        feed = feedparser.parse(get(root))
        if not feed.version:
            raise ForumError("源站未返回有效的 RSS/Atom")
        for item in feed.entries:
            url = urljoin(root, item.get("link", ""))
            if urlsplit(url).scheme not in ("http", "https") or not item.get("link"):
                continue
            key = name + ":feed:" + sources.digest(url)
            published = item.get("published_parsed") or item.get("updated_parsed")
            rows.append(dict(source="forum", uid=key, thread=key, kind="feed", url=url,
                title=plain_html(item.get("title")), body=plain_html(item.get("summary")),
                published=calendar.timegm(published) if published else None))
        next_page = None
    elif site["engine"]=="flarum":
        rows,has_next=flarum_discussions(name,root,page)
        next_page=page+1 if has_next and page<100 else None
    else:
        payload = json.loads(get(root + "/latest.json", params={"page":page}))["topic_list"]
        for topic in payload["topics"]:
            link = f"{root}/t/{int(topic['id'])}"
            thread = f"{name}:{int(topic['id'])}"
            rows.append(dict(source="forum", uid=thread+":listing", thread=thread, kind="snippet",
                title=topic["title"], body=plain_html(topic.get("excerpt")), url=link,
                published=timestamp(topic.get("created_at"))))
        next_page = page + 1 if payload.get("more_topics_url") and page < 100 else None
    return list_result(name,rows,next_page)


def search(name,query,page=0):
    """Search configured public APIs; a feed-only source has no remote search."""
    site=info(name)
    query=query.strip()
    if not 1<=len(query)<=180 or not 0<=page<=100:
        raise ForumError("关键词须为 1–180 字，页码范围 0–100")
    root=site["url"].rstrip("/")
    if site["engine"]=="flarum":
        rows,more=flarum_discussions(name,root,page,query)
    elif site["engine"]=="discourse":
        data=json.loads(get(root+"/search.json",params={"q":query,"page":page+1}))
        topics={x["id"]:x for x in data.get("topics") or []}
        rows=[]
        for item in data.get("posts") or []:
            topic=topics.get(item["topic_id"])
            if not topic:
                continue
            group=f"{name}:{topic['id']}"
            rows.append(dict(source="forum",uid=f"{group}:search:{item['id']}",thread=group,
                kind="snippet",url=f"{root}/t/{topic['id']}/{item['post_number']}",
                title=topic["title"],body=plain_html(item.get("blurb")),
                published=timestamp(item.get("created_at"))))
        more=bool((data.get("grouped_search_result") or {}).get("more_full_page_results"))
    else:
        if page:
            raise ForumError("该 RSS 源只支持检索已经同步的资料")
        with db.db() as c:
            rows=[dict(x) for x in c.execute("""SELECT thread,title,url,kind FROM docs WHERE source='forum'
                AND thread GLOB ? AND doc_contains(source,title,body,?)=1 ORDER BY updated DESC LIMIT 50""",
                (name+":feed:*",query))]
        return dict(forum=name,received=len(rows),changed=0,next_page=None,items=rows,scope="local_feed")
    return dict(list_result(name,rows,page+1 if more and page<100 else None),scope="platform_search")


def topic_base(name, topic):
    site = info(name)
    if site["engine"]=="rss":
        raise ForumError("此来源提供 RSS，帖子和回复可通过授权导出导入")
    if not 0<topic<2**63:
        raise ForumError("主题编号须为正整数")
    route="d" if site["engine"]=="flarum" else "t"
    return f"{site['url'].rstrip('/')}/{route}/{topic}"


def flarum_post(x):
    attributes=x["attributes"]
    if x.get("type")!="posts" or attributes.get("contentType")!="comment" or attributes.get("isHidden"):
        return None
    discussion=(x.get("relationships",{}).get("discussion") or {}).get("data") or {}
    if discussion.get("type")!="discussions":
        return None
    return dict(id=int(x["id"]),post_number=int(attributes["number"]),topic_id=int(discussion["id"]),
        cooked=attributes.get("contentHtml"),created_at=attributes.get("createdAt"))


def topic_snapshot(name,topic):
    base=topic_base(name,topic)
    site=info(name)
    if site["engine"]=="flarum":
        root=site["url"].rstrip("/")
        payload=json.loads(get(root+f"/api/discussions/{topic}"))
        data=payload["data"]
        if int(data["id"])!=topic:
            raise ForumError("论坛返回了不同的主题")
        entries=data["relationships"]["posts"]["data"]
        ids=list(dict.fromkeys(int(x["id"]) for x in entries if x["type"]=="posts"))
        posts=[post for x in payload.get("included",[]) if x.get("type")=="posts"
               and (post:=flarum_post(x)) is not None]
        return {"title":data["attributes"]["title"],"ids":ids,"posts":posts}
    payload=json.loads(get(base+".json"))
    stream=payload["post_stream"]
    return {"title":payload["title"],"ids":stream["stream"],"posts":stream["posts"]}


def read_posts(name,topic,title,selected,prefetched=()):
    base=topic_base(name,topic)
    if len(selected)>20 or any(type(i) is not int or i<=0 for i in selected):
        raise ForumError("一次可按编号读取最多 20 层")
    posts = {x["id"]:x for x in prefetched}
    missing = [i for i in selected if i not in posts]
    if missing:
        site=info(name)
        if site["engine"]=="flarum":
            endpoint=site["url"].rstrip("/")+"/api/posts"
            payload=json.loads(get(endpoint,params={"filter[id]":",".join(map(str,missing)),
                                                    "page[limit]":len(missing)}))
            fetched=[post for x in payload["data"] if (post:=flarum_post(x)) is not None]
        else:
            batch=json.loads(get(base+"/posts.json", params=[("post_ids[]", i) for i in missing]))
            fetched=batch["post_stream"]["posts"]
        posts.update({x["id"]:x for x in fetched if x["id"] in missing})
    rows = []
    group = f"{name}:{topic}"
    for i in selected:
        x = posts.get(i)
        if x is None or x.get("topic_id", topic) != topic:
            continue
        n = int(x["post_number"])
        parent = x.get("reply_to_post_number") or (1 if n != 1 else None)
        body = plain_html(x.get("cooked"))
        if body:
            rows.append(dict(source="forum", uid=f"{group}:{n}", thread=group, title=title,
                kind="post" if n == 1 else "comment", parent=f"{group}:{parent}" if parent else "",
                url=f"{base}/{n}", body=body, published=timestamp(x.get("created_at"))))
    return dict(forum=name,title=title,thread=group,received=len(rows),changed=save(rows),
                skipped=len(selected)-len(rows))


def thread(name, topic, offset=0, limit=20):
    if offset < 0 or not 1 <= limit <= 20:
        raise ForumError("偏移非负，每批 1–20 条")
    snapshot=topic_snapshot(name,topic)
    ids=snapshot["ids"]
    selected=ids[offset:offset+limit]
    result=read_posts(name,topic,snapshot["title"],selected,snapshot["posts"])
    return dict(result,total=len(ids),
        next_offset=offset+len(selected) if offset+len(selected)<len(ids) else None)


def monitored():
    results = []
    for name, site in settings().items():
        if not site.get("monitor",False):
            continue
        try:
            result = listing(name)
            results.append({"source":name,"ok":True,"changed":result["changed"]})
        except (ValueError, KeyError, TypeError) as e:
            results.append({"source":name,"ok":False,"detail":str(e)[:100]})
    return results

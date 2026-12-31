"""Domestic search results, Zhihu answer pages and discussion exports."""
import json
import re
from urllib.parse import urlsplit,parse_qs
import httpx
import sources
import store_db as s
import bili

def identify(raw):
    u=urlsplit(raw)
    domain=u.hostname
    if u.scheme not in ("http","https") or u.username or u.password:
        raise ValueError("需要平台原始链接")
    path=u.path.rstrip("/")
    if domain in {"tieba.baidu.com","m.tieba.baidu.com"}:
        m=re.fullmatch(r"/p/(\d+)",path)
        if m:
            return "tieba",m[1],"post:"+m[1],"https://tieba.baidu.com/p/"+m[1],1
    if domain in {"www.zhihu.com","zhihu.com","m.zhihu.com"}:
        m=re.fullmatch(r"/question/(\d+)(?:/answer/(\d+))?",path)
        if m:
            qid="question:"+m[1]
            return "zhihu",qid,"answer:"+m[2] if m[2] else qid,"https://www.zhihu.com"+path,1
    if domain=="zhuanlan.zhihu.com":
        m=re.fullmatch(r"/p/(\d+)",path)
        if m:
            key="article:"+m[1]
            return "zhihu",key,key,"https://zhuanlan.zhihu.com"+path,1
    if domain in {"www.bilibili.com","bilibili.com","m.bilibili.com"}:
        m=re.fullmatch(r"/video/(BV[a-zA-Z0-9]{10})",path)
        if m:
            part=bili.part_number(parse_qs(u.query).get("p",["1"])[0])
            return "bilibili",m[1],f"{m[1]}:{part}",bili.url(m[1],part),part
    raise ValueError("只支持知乎问题、回答、专栏文章，贴吧帖子和 B 站 BV 视频链接")

def collect(lines):
    if len(lines)>500000 or len(lines.splitlines())>2000:
        raise ValueError("每批不超过 2000 行、50 万字符")
    errors=[]
    rows={}
    for n,line in enumerate(lines.splitlines(),1):
        if not line.strip():
            continue
        location,*rest=line.strip().split(None,1)
        try:
            source,thread,key,url,part=identify(location)
        except ValueError:
            errors.append(n)
            continue
        uid="bookmark:"+key
        record=(source,uid)
        title=rest[0].strip()[:250] if rest else ""
        if not title and record in rows:
            continue
        rows[record]=dict(source=source,uid=uid,url=url,title=title,body="",thread=thread,
                          kind="bookmark",part=part)
    with s.db() as c:
        c.execute("BEGIN IMMEDIATE")
        for (source,uid),row in rows.items():
            if not row["title"]:
                prev=c.execute("SELECT title FROM docs WHERE source=? AND uid=?",(source,uid)).fetchone()
                row["title"]=prev[0] if prev else row["thread"]
        changed=s.save(c,rows.values())
    return {"accepted":len(rows),"changed":changed,"invalid_lines":errors}

def zh_answers(question,offset=0,pages=1):
    source,thread,_,_,_=identify(question.strip())
    if source!="zhihu" or not thread.startswith("question:"):
        raise ValueError("请输入知乎问题或回答链接")
    if not 1<=pages<=5 or not 0<=offset<=2**63-1:
        raise ValueError("页数为 1–5，起始偏移须为非负整数")
    qid=thread.split(":")[1]
    question_url=f"https://www.zhihu.com/question/{qid}"
    with s.db() as c:
        known=c.execute("""SELECT title FROM docs WHERE source='zhihu' AND thread=?
                     AND title!=? AND kind IN ('bookmark','snippet','post') ORDER BY id LIMIT 1""",(thread,thread)).fetchone()
    result=dict(question=question_url,thread=thread,pages=0,requests=0,changed=0,ids=[],next_offset=offset,
                complete=False,error="")
    for _ in range(pages):
        try:
            result["requests"]+=1
            page=sources.zh_request("question_answers",dict(QuestionUrl=question_url,Offset=offset,Limit=50))
            rows=[]
            for item in page["Items"]:
                text=sources.plain(item["Summary"])
                if not text:
                    continue
                src,group,uid,url,_=identify(item["Url"])
                if src!="zhihu" or group!=thread or not uid.startswith("answer:"):
                    raise ValueError("回答链接与问题不一致")
                rows.append(dict(source="zhihu",thread=thread,uid="summary:"+uid,kind="answer_summary",
                                 url=url,title=known[0] if known else f"知乎问题 {qid}",body=text))
            with s.db() as c:
                result["changed"]+=s.save(c,rows)
                result["ids"].extend(c.execute("SELECT id FROM docs WHERE source='zhihu' AND uid=?",
                                                (r["uid"],)).fetchone()[0] for r in rows)
            result["pages"]+=1
            paging=page.get("Paging") or {}
            if paging.get("IsEnd") is True:
                result.update(complete=True,next_offset=None)
                break
            nxt=paging.get("NextOffset")
            if paging.get("IsEnd") is not False or type(nxt)!=int or not offset<nxt<=2**63-1:
                result.update(next_offset=None,error="分页信息缺失或未前进，已停止，不能判断是否完整")
                break
            offset=nxt
            result["next_offset"]=offset
        except httpx.HTTPStatusError as exc:
            result["error"]=f"知乎请求失败，HTTP {exc.response.status_code}"
            break
        except (ValueError,KeyError,TypeError,httpx.HTTPError) as exc:
            result["error"]=str(exc)[:100] if type(exc) is ValueError else "网络或响应格式异常"
            break
    result["ids"]=list(dict.fromkeys(result["ids"]))
    return result

def tieba_rows(obj):
    """Read an authorized export in thread/post_list form, including nested sub_post_list."""
    meta=obj["thread"]
    tid=str(meta.get("id") or meta.get("tid") or "")
    if not tid.isdigit():
        raise ValueError("贴吧导出缺少 thread.id")
    title=meta.get("title") or f"贴吧主题 {tid}"
    base=f"https://tieba.baidu.com/p/{tid}"
    def row(post,parent="",depth=0):
        if depth>16:
            raise ValueError("楼中楼嵌套超过 16 层")
        pid=str(post.get("id") or post.get("pid") or "")
        if not pid.isdigit():
            raise ValueError("帖子楼层缺少 id")
        uid="export:"+tid+":"+pid
        body=post.get("content") or post.get("text") or ""
        if isinstance(body,list):
            body="".join(str(x.get("text","")) for x in body if isinstance(x,dict))
        if not isinstance(body,str):
            raise ValueError("帖子内容格式不支持")
        floor=post.get("floor")
        if body.strip():
            yield dict(source="tieba",uid=uid,thread=tid,title=title,body=body,
                       parent=parent,kind="post" if str(floor)=="1" and not parent else "comment",
                       url=base+"?pid="+pid+"#"+pid,published=int(post.get("time") or 0) or None)
        replies=post.get("sub_post_list") or []
        if isinstance(replies,dict):
            replies=replies.get("sub_post_list") or []
        for reply in replies:
            yield from row(reply,uid,depth+1)
    for post in obj["post_list"]:
        yield from row(post)


def tieba_html(path):
    """Parse a manually saved Tieba thread from its saved DOM."""
    from bs4 import BeautifulSoup
    if path.stat().st_size > 30_000_000:
        raise ValueError("贴吧 HTML 超过 30 MB")
    html = BeautifulSoup(path.read_bytes(),"html.parser")
    for element in html.select("script,style,template,noscript"):
        element.decompose()
    match = re.fullmatch(r"tieba[._-](\d{1,19})(?:[._-].*)?",path.stem,re.I)
    tid = match[1] if match else ""
    canonical = html.find("link",rel="canonical")
    if canonical and canonical.get("href"):
        try:
            source, candidate, _, _, _ = identify(canonical["href"])
        except ValueError:
            source = ""
        if source=="tieba":
            if tid and candidate!=tid:
                raise ValueError("文件名中的帖子编号与 HTML 的原始地址不同")
            tid=candidate
    if not tid:
        raise ValueError("缺少贴吧帖子编号，请命名为 tieba.帖子编号.html")
    heading = html.select_one("h1.core_title_txt, h3.core_title_txt, h1")
    title = heading.get_text(" ",strip=True) if heading else f"贴吧主题 {tid}"
    post_list=[]

    def field(node):
        try:
            data=json.loads(node.get("data-field","{}"))
            return data if isinstance(data,dict) else {}
        except ValueError:
            return {}

    for node in html.select(".l_post, .j_l_post"):
        data=field(node).get("content") or {}
        main=node.select_one(".d_post_content")
        if main is None or not isinstance(data,dict):
            continue
        pid=data.get("post_id") or re.sub(r"^post_content_","",main.get("id",""))
        if not str(pid).isdigit():
            continue
        replies=[]
        for child in node.select(".lzl_single_post, .j_lzl_s_p"):
            payload=field(child)
            who=payload.get("spid") or child.get("data-spid","")
            body=child.select_one(".lzl_content_main")
            if str(who).isdigit() and body:
                replies.append(dict(id=who,content=body.get_text(" ",strip=True)))
        post_list.append(dict(id=pid,floor=data.get("post_no"),content=main.get_text(" ",strip=True),
                              sub_post_list=replies))
    if not post_list:
        raise ValueError("HTML 没有保存可读取的贴吧楼层")
    yield from tieba_rows({"thread":{"id":tid,"title":title},"post_list":post_list})

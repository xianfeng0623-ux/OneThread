"""Read-only adapters for the pinned zhihu-cli and aiotieba packages."""
import asyncio
import json
import logging
import os
import re
import subprocess
from pathlib import Path
from urllib.parse import parse_qs,urlsplit

import community
import forums
import store_db as db

PRIVATE=db.DATA/"connectors/private"
ZH_CONFIG=PRIVATE/"zhihu-web.json"
TIEBA_CONFIG=PRIVATE/"tieba-web.json"
ZH_CLI=db.ROOT/"connectors/node_modules/zhihu-cli/scripts/cli.js"


class ReadError(ValueError):
    pass


def status():
    return {"zhihu_web":{"installed":ZH_CLI.is_file(),"configured":ZH_CONFIG.is_file()},
            "tieba_web":{"configured":TIEBA_CONFIG.is_file()}}


def store(rows):
    rows=list({(x["source"],x["uid"]):x for x in rows}.values())
    with db.db() as c:
        changed=db.save(c,rows)
    return dict(received=len(rows),changed=changed,items=[
        {k:x.get(k) for k in ("uid","thread","title","kind","url","parent") if k in x} for x in rows])


def zh_call(*args):
    if not ZH_CLI.is_file():
        raise ReadError("知乎 CLI 未安装")
    if not ZH_CONFIG.is_file():
        raise ReadError("请运行 platform-login.cmd zhihu 完成登录")
    env=dict(os.environ,ZHIHU_CLI_CONFIG=str(ZH_CONFIG))
    try:
        p=subprocess.run(["node",str(ZH_CLI),*map(str,args)],cwd=db.ROOT,
            env=env,capture_output=True,timeout=35,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    except subprocess.TimeoutExpired:
        raise ReadError("知乎请求超时") from None
    try:
        payload=json.loads(p.stdout if not p.returncode else p.stderr)
    except ValueError:
        raise ReadError("知乎 CLI 返回异常") from None
    if not isinstance(payload,dict) or not payload.get("ok") or p.returncode:
        error=payload.get("error",{}) if isinstance(payload,dict) else {}
        code=error.get("status")
        raise ReadError(f"知乎请求失败 HTTP {code}" if isinstance(code,int) else "知乎请求失败，请检查登录或源站响应")
    return payload


def pages(offset,limit,payload):
    paging=payload.get("paging") or {}
    if paging.get("is_end") is True or paging.get("isEnd") is True:
        return None
    next_url=paging.get("next")
    if isinstance(next_url,str):
        raw=parse_qs(urlsplit(next_url).query).get("offset",[""])[0]
        if raw.isdigit() and offset<int(raw)<=10000:
            return int(raw)
    if paging.get("is_end") is False and len(payload.get("data") or [])>=limit and offset+limit<=10000:
        return offset+limit
    return None


def zh_bounds(offset,limit):
    if not 0<=offset<=10000 or not 1<=limit<=20:
        raise ReadError("偏移 0–10000，每批 1–20 条")


def zh_ref(ref):
    src,thread,key,url,_=community.identify(ref)
    if src!="zhihu":
        raise ReadError("需要知乎问题、回答或专栏文章原始链接")
    return thread,key,url


def zh_row(item,kind,thread,url,key,title,body,parent=""):
    return dict(source="zhihu",uid=key,thread=thread,title=forums.plain_html(title),
        body=forums.plain_html(body),kind=kind,url=url,parent=parent,
        published=item.get("createdTime"))


def zhihu_search(query,offset=0,limit=10):
    zh_bounds(offset,limit)
    if not 1<=len(query.strip())<=180:
        raise ReadError("关键词 1–180 字")
    payload=zh_call("search","--query",query,"--limit",limit,"--offset",offset)
    rows=[]
    for item in payload["data"]:
        ident=str(item.get("id") or "")
        kind=item.get("type")
        if not ident.isdigit() or kind not in ("question","article"):
            continue
        key=f"{kind}:{ident}"
        url=f"https://www.zhihu.com/question/{ident}" if kind=="question" else f"https://zhuanlan.zhihu.com/p/{ident}"
        rows.append(zh_row(item,"snippet",key,url,"web-search:"+key,item.get("title"),item.get("excerpt")))
    return dict(status="ok" if rows else "empty",next_offset=pages(offset,limit,payload),**store(rows))


def zhihu_read(ref,section="detail",offset=0,limit=10):
    zh_bounds(offset,limit)
    thread,key,url=zh_ref(ref)
    kind,ident=key.split(":")
    rows=[]
    nxt=None
    if section=="detail":
        payload=zh_call(kind,"show",ident)
        item=payload["data"]
        if str(item.get("id"))!=ident:
            raise ReadError("知乎响应与目标内容不一致")
        body=item.get("content") or item.get("detail")
        title=item.get("title") or item.get("questionTitle") or thread
        rows=[zh_row(item,"article" if body else "snippet",thread,url,"web:"+key,title,body or item.get("excerpt"))]
    elif section=="answers" and thread.startswith("question:"):
        qid=thread.split(":")[1]
        payload=zh_call("question","answers",qid,"--limit",limit,"--offset",offset)
        for item in payload["data"]:
            ident=str(item.get("id") or "")
            if not ident.isdigit():
                continue
            url=f"https://www.zhihu.com/question/{qid}/answer/{ident}"
            rows.append(zh_row(item,"answer_summary",thread,url,"web-summary:"+ident,
                item.get("questionTitle") or thread,item.get("excerpt")))
        nxt=pages(offset,limit,payload)
    elif section=="comments" and kind=="answer":
        payload=zh_call("answer","comments",ident,"--limit",limit,"--offset",offset)
        for item in payload["data"]:
            cid=str(item.get("id") or "")
            if cid.isdigit():
                rows.append(zh_row(item,"comment",thread,url,"web-comment:"+cid,
                    f"知乎回答 {ident}",item.get("content"),"web:"+key))
        nxt=pages(offset,limit,payload)
    else:
        raise ReadError("detail 支持问题/回答/文章；answers 支持问题；comments 支持回答")
    return dict(status="ok" if rows else "empty",section=section,next_offset=nxt,**store(rows))


def tieba_credentials():
    if not TIEBA_CONFIG.is_file():
        return {}
    obj=json.loads(TIEBA_CONFIG.read_text(encoding="utf-8"))
    return {k:v for k,v in obj.items() if k in ("BDUSS","STOKEN")}


def tb_row(tid,pid,title,body,kind="comment",parent="",published=None,root=""):
    url=f"https://tieba.baidu.com/p/{tid}"
    if root:
        url+=f"?pid={root}&cid={pid}#{pid}"
    elif pid:
        url+=f"?pid={pid}#{pid}"
    uid=f"export:{tid}:{pid}" if kind!="snippet" else f"web-search:{tid}:{pid}"
    return dict(source="tieba",thread=str(tid),uid=uid,title=forums.plain_html(title),body=body or "",
                kind=kind,parent=f"export:{tid}:{parent}" if parent else "",published=published or None,url=url)


def tb_check(result):
    if result.err:
        raise ReadError("贴吧请求失败："+type(result.err).__name__)


async def tb_collect(operation,query="",forum="",tid=0,root=0,page=1,limit=10):
    import aiotieba
    aiotieba.logging.get_logger().setLevel(logging.CRITICAL)
    if not 1<=page<=100 or not 1<=limit<=20:
        raise ReadError("页码 1–100，每页 1–20 条（楼中楼由源站决定）")
    rows=[]
    threads=[]
    async with aiotieba.Client(**tieba_credentials()) as client:
        if operation=="search":
            if not 1<=len(query.strip())<=180:
                raise ReadError("关键词 1–180 字")
            result=await (client.search_in_forum(forum,query,page,rn=limit) if forum else
                          client.search_global(query,page,rn=limit))
            tb_check(result)
            for x in result.objs:
                if x.tid:
                    rows.append(tb_row(x.tid,x.pid,x.title,getattr(x,"content",getattr(x,"text","")),
                        "snippet",published=x.create_time))
        elif operation=="threads":
            if not forum.strip() or len(forum)>100:
                raise ReadError("需要贴吧名称")
            result=await client.get_threads(forum,page,rn=limit)
            tb_check(result)
            for x in result.objs:
                rows.append(tb_row(x.tid,x.pid,x.title,x.text,"snippet",published=x.create_time))
        elif operation=="read":
            if not 0<tid<2**63 or root<0 or root>=2**63:
                raise ReadError("帖子或楼层编号无效")
            if root:
                result=await client.get_comments(tid,root,page)
                tb_check(result)
                title=result.thread.title or f"贴吧主题 {tid}"
                for x in result.objs:
                    if x.tid in (0,tid) and x.pid:
                        rows.append(tb_row(tid,x.pid,title,x.text,parent=root,published=x.create_time,root=root))
            else:
                result=await client.get_posts(tid,page,rn=limit,with_comments=True)
                tb_check(result)
                title=result.thread.title or f"贴吧主题 {tid}"
                for x in result.objs:
                    if x.tid not in (0,tid) or not x.pid:
                        continue
                    rows.append(tb_row(tid,x.pid,title,x.text,"post" if x.floor==1 else "comment",published=x.create_time))
                    if x.reply_num:
                        threads.append(dict(pid=x.pid,reply_count=x.reply_num))
                    for c in x.comments:
                        if c.pid:
                            rows.append(tb_row(tid,c.pid,title,c.text,parent=x.pid,published=c.create_time,root=x.pid))
        else:
            raise ReadError("未知贴吧读取操作")
    return dict(status="ok" if rows else "empty",next_page=page+1 if result.has_more and page<100 else None,
                threads=threads,**store(rows))


def tieba_search(query,forum="",page=1,limit=10):
    return asyncio.run(tb_collect("search",query,forum,page=page,limit=limit))


def tieba_latest(forum,page=1,limit=10):
    return asyncio.run(tb_collect("threads",forum=forum,page=page,limit=limit))


def tieba_read(ref,page=1,root=0,limit=10):
    value=str(ref)
    if not value.isdigit():
        source,value,_,_,_=community.identify(value)
        if source!="tieba":
            raise ReadError("需要百度贴吧帖子链接或 tid")
    return asyncio.run(tb_collect("read",tid=int(value),root=root,page=page,limit=limit))

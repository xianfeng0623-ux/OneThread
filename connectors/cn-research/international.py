"""Read-only YouTube Data API and approved Reddit Data API access."""
import json
import os
import re
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
import httpx
from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException
import store_db as db


GOOGLE_CAPTIONS_SCOPE = "https://www.googleapis.com/auth/youtube.force-ssl"
YT_VIDEO = re.compile(r"[A-Za-z0-9_-]{11}")
YT_CHANNEL = re.compile(r"UC[A-Za-z0-9_-]{22}")
RD_ID = re.compile(r"[a-z0-9]{1,16}")


class ProviderError(ValueError):
    pass


def request(method, url, **kwargs):
    try:
        response = httpx.request(method, url, timeout=18, follow_redirects=False, **kwargs)
    except httpx.HTTPError:
        raise ProviderError("平台网络请求失败") from None
    if not response.is_success:
        detail = ""
        try:
            entries = response.json().get("error", {}).get("errors", [])
            reason = entries[0].get("reason", "") if entries else ""
            if re.fullmatch(r"[A-Za-z0-9_]{1,70}", reason):
                detail = " " + reason
        except (ValueError, AttributeError, TypeError):
            pass
        raise ProviderError(f"平台返回 HTTP {response.status_code}{detail}")
    return response


def youtube_id(value):
    value = value.strip()
    if YT_VIDEO.fullmatch(value):
        return value
    u = urlsplit(value)
    if u.scheme not in ("http","https") or u.username or u.password:
        raise ProviderError("需要 YouTube 视频编号或链接")
    parts = u.path.strip("/").split("/")
    result = ""
    if u.hostname == "youtu.be" and len(parts) == 1:
        result = parts[0]
    elif u.hostname in ("youtube.com","www.youtube.com","m.youtube.com"):
        if u.path == "/watch":
            result = parse_qs(u.query).get("v", [""])[0]
        elif len(parts) == 2 and parts[0] in ("shorts","live","embed"):
            result = parts[1]
    if not YT_VIDEO.fullmatch(result):
        raise ProviderError("链接中没有受支持的 YouTube 视频编号")
    return result


def youtube_url(video,start=None):
    url=f"https://www.youtube.com/watch?v={youtube_id(video)}"
    return url if start is None else url+f"&t={int(start)}s"


def youtube_channel_id(value):
    value=value.strip()
    if YT_CHANNEL.fullmatch(value):
        return value
    url=urlsplit(value)
    if (url.scheme in ("http","https") and url.hostname in ("youtube.com","www.youtube.com","m.youtube.com")
            and not url.username and not url.password):
        parts=url.path.strip("/").split("/")
        if len(parts) in (2,3) and parts[0]=="channel" and YT_CHANNEL.fullmatch(parts[1]):
            return parts[1]
        if url.path=="/feeds/videos.xml":
            channel=parse_qs(url.query).get("channel_id",[""])[0]
            if YT_CHANNEL.fullmatch(channel):
                return channel
    raise ProviderError("请提供 UC 开头的频道 ID、/channel/ 链接或官方频道订阅地址")


def youtube_feed(channel,limit=15):
    channel=youtube_channel_id(channel)
    if not 1<=limit<=50:
        raise ProviderError("订阅结果范围 1–50 条，以频道实际返回为准")
    response=request("GET","https://www.youtube.com/feeds/videos.xml",params={"channel_id":channel})
    ns={"atom":"http://www.w3.org/2005/Atom","yt":"http://www.youtube.com/xml/schemas/2015",
        "media":"http://search.yahoo.com/mrss/"}
    try:
        feed=ElementTree.fromstring(response.content,forbid_dtd=True)
    except (ElementTree.ParseError,DefusedXmlException):
        raise ProviderError("频道订阅没有返回有效的 Atom XML") from None
    if feed.tag!="{http://www.w3.org/2005/Atom}feed" or feed.findtext("yt:channelId",namespaces=ns)!=channel:
        raise ProviderError("订阅内容与所查询的频道不一致")
    items=[]
    seen=set()
    for entry in feed.findall("atom:entry",ns):
        video=entry.findtext("yt:videoId",default="",namespaces=ns)
        if not YT_VIDEO.fullmatch(video) or video in seen:
            continue
        if entry.findtext("yt:channelId",default="",namespaces=ns)!=channel:
            continue
        seen.add(video)
        items.append(dict(id=video,url=youtube_url(video),title=entry.findtext("atom:title",default="",namespaces=ns),
            published=entry.findtext("atom:published",namespaces=ns),updated=entry.findtext("atom:updated",namespaces=ns),
            body=entry.findtext("media:group/media:description",default="",namespaces=ns)))
        if len(items)==limit:
            break
    return dict(channel=channel,title=feed.findtext("atom:title",default="",namespaces=ns),items=items)


def youtube_oembed(ref):
    video=youtube_id(ref)
    url=youtube_url(video)
    result=request("GET","https://www.youtube.com/oembed",params={"url":url,"format":"json"}).json()
    if result.get("provider_name")!="YouTube" or result.get("type")!="video":
        raise ProviderError("视频未返回有效的 YouTube oEmbed 信息")
    return dict(id=video,url=url,title=result["title"],channel=result.get("author_name"),
        channel_url=result.get("author_url"),thumbnail=result.get("thumbnail_url"))


def youtube_local_id(stem):
    match=re.fullmatch(r"youtube[._-]([A-Za-z0-9_-]{11})(?:\.[A-Za-z0-9_-]+)*",stem,re.I)
    return match[1] if match else None


def yt_token_file():
    return db.ROOT / "connectors" / "private" / "youtube-oauth.json"


def youtube_login(client_file:Path):
    from google_auth_oauthlib.flow import InstalledAppFlow
    data = json.loads(client_file.read_text(encoding="utf-8-sig"))
    config = data.get("installed",{})
    if config.get("auth_uri") not in {"https://accounts.google.com/o/oauth2/auth",
                                     "https://accounts.google.com/o/oauth2/v2/auth"} or config.get("token_uri") != "https://oauth2.googleapis.com/token":
        raise ProviderError("需要 Google Cloud 下载的 Desktop app OAuth 配置")
    flow = InstalledAppFlow.from_client_config(data, scopes=[GOOGLE_CAPTIONS_SCOPE])
    credentials = flow.run_local_server(host="127.0.0.1", port=0, timeout_seconds=180)
    path = yt_token_file()
    path.parent.mkdir(exist_ok=True)
    path.write_text(credentials.to_json(), encoding="utf-8")
    return {"configured":True,"provider":"youtube_captions"}


def yt_token():
    token = os.getenv("YOUTUBE_OAUTH_TOKEN")
    if token:
        return token
    path = yt_token_file()
    if not path.is_file():
        raise ProviderError("需要 YouTube 字幕编辑授权，请运行 youtube-login")
    from google.auth.transport.requests import Request
    from google.auth.exceptions import GoogleAuthError
    from google.oauth2.credentials import Credentials
    credentials = Credentials.from_authorized_user_file(str(path), scopes=[GOOGLE_CAPTIONS_SCOPE])
    if not credentials.valid:
        try:
            credentials.refresh(Request())
        except GoogleAuthError:
            raise ProviderError("YouTube OAuth 已失效，请重新登录") from None
    return credentials.token


def youtube_request(action, params, *, oauth=False):
    target = "https://youtube.googleapis.com/youtube/v3/" + action
    if oauth:
        return request("GET", target, params=params, headers={"Authorization":"Bearer "+yt_token()})
    key = os.getenv("YOUTUBE_API_KEY")
    if not key:
        raise ProviderError("未配置 YOUTUBE_API_KEY，请运行 configure")
    return request("GET", target, params=params, headers={"X-Goog-Api-Key":key})


def youtube_search(query, page="", limit=20):
    if not 1 <= len(query.strip()) <= 200 or not 1 <= limit <= 50:
        raise ProviderError("关键词须为 1–200 字，每页 1–50 条")
    data = youtube_request("search", dict(part="snippet",type="video",q=query.strip(),
        maxResults=limit,**({"pageToken":page} if page else {}))).json()
    items=[]
    for row in data["items"]:
        video=row["id"].get("videoId")
        if not video:
            continue
        snippet=row["snippet"]
        items.append(dict(id=video,url=f"https://www.youtube.com/watch?v={video}",
            title=snippet["title"],body=snippet.get("description",""),published=snippet.get("publishedAt")))
    return {"items":items,"next_page":data.get("nextPageToken")}


def youtube_videos(refs):
    ids = list(dict.fromkeys(youtube_id(ref) for ref in refs))
    if not 1 <= len(ids) <= 50:
        raise ProviderError("一次查询 1–50 个 YouTube 视频")
    data = youtube_request("videos", dict(part="snippet,contentDetails,statistics",id=",".join(ids))).json()
    items = []
    for row in data["items"]:
        x = row["snippet"]
        items.append(dict(id=row["id"],url=f"https://www.youtube.com/watch?v={row['id']}",
            title=x["title"],body=x.get("description",""),published=x.get("publishedAt"),
            duration=row.get("contentDetails",{}).get("duration"),
            has_captions=row.get("contentDetails",{}).get("caption")=="true",
            statistics=row.get("statistics",{})))
    found = {row["id"] for row in items}
    return {"items":items,"unavailable":[value for value in ids if value not in found]}


def yt_comment(row, video):
    x = row["snippet"]
    video = x.get("videoId") or video
    return dict(id=row["id"],parent=x.get("parentId"),body=x.get("textDisplay",""),
        published=x.get("publishedAt"),likes=x.get("likeCount"),
        url=f"https://www.youtube.com/watch?v={video}&lc={row['id']}" if video else "")


def youtube_comments(ref="", parent="", page="", limit=50, order="time"):
    if not 1 <= limit <= 100 or order not in ("time","relevance"):
        raise ProviderError("每页 1–100 条，排序为 time 或 relevance")
    video = youtube_id(ref) if ref else ""
    params = dict(part="snippet",textFormat="plainText",maxResults=limit)
    if page:
        params["pageToken"]=page
    if parent:
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,200}",parent):
            raise ProviderError("评论编号格式无效")
        data=youtube_request("comments",dict(params,parentId=parent)).json()
        items=[yt_comment(x,video) for x in data["items"]]
    else:
        if not video:
            raise ProviderError("需要视频链接或评论编号")
        data=youtube_request("commentThreads",dict(params,videoId=video,order=order)).json()
        items=[dict(yt_comment(x["snippet"]["topLevelComment"],video),
                    reply_count=x["snippet"]["totalReplyCount"]) for x in data["items"]]
    return {"items":items,"next_page":data.get("nextPageToken")}


def youtube_captions(ref):
    video = youtube_id(ref)
    data = youtube_request("captions",dict(part="snippet",videoId=video),oauth=True).json()
    return {"video":video,"items":[dict(id=x["id"],language=x["snippet"]["language"],
        name=x["snippet"].get("name"),kind=x["snippet"].get("trackKind")) for x in data["items"]]}


def youtube_caption(track, format="vtt"):
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,200}",track) or format not in ("vtt","srt","ttml"):
        raise ProviderError("字幕轨道编号或格式无效")
    data=youtube_request("captions/"+track,{"tfmt":format},oauth=True)
    return {"track":track,"format":format,"text":data.content.decode("utf-8-sig")}


def reddit_auth():
    username = os.getenv("REDDIT_CONTACT","")
    if not re.fullmatch(r"[A-Za-z0-9_-]{3,30}",username):
        raise ProviderError("请配置已获准应用的 REDDIT_CONTACT")
    agent = f"windows:cn.research:0.1 (by /u/{username})"
    token = os.getenv("REDDIT_ACCESS_TOKEN")
    if not token:
        client, secret, refresh = (os.getenv(k) for k in ("REDDIT_CLIENT_ID","REDDIT_CLIENT_SECRET","REDDIT_REFRESH_TOKEN"))
        if not client or not refresh or secret is None:
            raise ProviderError("Reddit 需要批准后的 OAuth 访问或刷新令牌")
        data = request("POST","https://www.reddit.com/api/v1/access_token",
            auth=(client,secret),headers={"User-Agent":agent},
            data={"grant_type":"refresh_token","refresh_token":refresh}).json()
        token=data.get("access_token")
        if not token:
            raise ProviderError("Reddit OAuth 刷新未返回访问令牌")
    return {"Authorization":"Bearer "+token,"User-Agent":agent}


def reddit_request(path,params):
    res=request("GET","https://oauth.reddit.com"+path,params=dict(params,raw_json=1),
                headers=reddit_auth())
    return res.json(), {"remaining":res.headers.get("X-Ratelimit-Remaining"),
                        "reset_seconds":res.headers.get("X-Ratelimit-Reset")}


def reddit_id(value):
    value=value.strip()
    if RD_ID.fullmatch(value):
        return value
    u=urlsplit(value)
    if u.scheme in ("http","https") and u.hostname in {"reddit.com","www.reddit.com","old.reddit.com","redd.it"}:
        m = re.match(r"^/(?:r/[A-Za-z0-9_]+/)?comments/([a-z0-9]{1,16})(?:/|$)",u.path)
        if m:
            return m[1]
        if u.hostname=="redd.it" and RD_ID.fullmatch(u.path.strip("/")):
            return u.path.strip("/")
    raise ProviderError("需要 Reddit 帖子编号或 comments 链接")


def rd_post(item):
    path=item.get("permalink") or ""
    return dict(id=item["id"],title=item.get("title",""),body=item.get("selftext",""),
                url="https://www.reddit.com"+path,published=item.get("created_utc"),
                score=item.get("score"),reply_count=item.get("num_comments"))


def reddit_listing(query="", subreddit="", after="", limit=25):
    if not 1<=limit<=100 or len(query)>250:
        raise ProviderError("关键词不超过 250 字，每批 1–100 条")
    if subreddit and not re.fullmatch(r"[A-Za-z0-9_]{2,21}",subreddit):
        raise ProviderError("subreddit 格式无效")
    if after and not re.fullmatch(r"t3_[a-z0-9]{1,16}",after):
        raise ProviderError("after 应使用接口返回的游标")
    if not query.strip() and not subreddit:
        raise ProviderError("请提供关键词或 subreddit")
    root=f"/r/{subreddit}" if subreddit else ""
    params={"limit":limit}
    if after:
        params["after"]=after
    if query.strip():
        params.update(q=query.strip(),restrict_sr=int(bool(subreddit)),sort="relevance")
    data,rate=reddit_request(root+("/search" if query.strip() else "/new"),params)
    listing=data["data"]
    return {"items":[rd_post(x["data"]) for x in listing["children"] if x["kind"]=="t3"],
            "after":listing.get("after"),"rate":rate}


def rd_comments(nodes,post_id):
    items,more=[],[]
    work=list(reversed(nodes))
    while work:
        node=work.pop()
        x=node["data"]
        if node["kind"]=="more":
            more.extend(x.get("children") or [])
        if node["kind"]!="t1":
            continue
        if x.get("body") not in (None,"[removed]","[deleted]"):
            items.append(dict(id=x["id"],parent=x.get("parent_id"),body=x["body"],
                published=x.get("created_utc"),score=x.get("score"),
                url=f"https://www.reddit.com/comments/{post_id}/_/{x['id']}/"))
        replies=x.get("replies")
        if isinstance(replies,dict):
            work.extend(reversed(replies["data"]["children"]))
    return {"items":items,"more":list(dict.fromkeys(more))}


def reddit_thread(ref, limit=25, sort="top"):
    post=reddit_id(ref)
    if not 1<=limit<=100 or sort not in ("top","new","confidence","old","controversial","qa"):
        raise ProviderError("请检查评论数量或排序")
    data,rate=reddit_request(f"/comments/{post}",dict(limit=limit,sort=sort))
    result=rd_comments(data[1]["data"]["children"],post)
    return dict(result,post=rd_post(data[0]["data"]["children"][0]["data"]),rate=rate)


def reddit_more(ref, ids):
    post=reddit_id(ref)
    if not 1<=len(ids)<=100 or not all(RD_ID.fullmatch(x) for x in ids):
        raise ProviderError("请从 more 传入 1–100 个评论编号")
    data,rate=reddit_request("/api/morechildren",dict(api_type="json",link_id="t3_"+post,
        children=",".join(dict.fromkeys(ids))))
    result=data["json"]
    if result.get("errors"):
        raise ProviderError("Reddit 拒绝展开这批评论")
    return dict(rd_comments(result["data"]["things"],post),rate=rate)


def status():
    reddit_token = bool(os.getenv("REDDIT_ACCESS_TOKEN") or
                        (os.getenv("REDDIT_CLIENT_ID") and os.getenv("REDDIT_REFRESH_TOKEN")
                         and os.getenv("REDDIT_CLIENT_SECRET") is not None))
    return {"youtube": {"api_key":bool(os.getenv("YOUTUBE_API_KEY")),
                        "captions_oauth":bool(os.getenv("YOUTUBE_OAUTH_TOKEN") or yt_token_file().is_file())},
            "reddit":{"oauth":reddit_token,"contact":bool(os.getenv("REDDIT_CONTACT"))}}

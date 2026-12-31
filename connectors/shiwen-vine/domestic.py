"""Domestic platform URL routing and public QQ group discovery."""
import re
from urllib.parse import urlsplit

DOMAINS={"bilibili":"bilibili.com","zhihu":"zhihu.com","tieba":"tieba.baidu.com"}


def classify(url):
    p=urlsplit(url); host=(p.hostname or "").lower(); path=p.path
    for platform,domain in DOMAINS.items():
        if host!=domain and not host.endswith("."+domain): continue
        if platform=="bilibili":
            m=re.search(r"/video/(BV[A-Za-z0-9]+)",path,re.I)
            return platform,m[1] if m else ""
        if platform=="zhihu":
            m=re.search(r"/question/(\d+)",path)
            if m: return platform,"question:"+m[1]
            m=re.search(r"/(?:p|tardis/(?:zm|bd)/art)/(\d+)",path)
            return platform,"article:"+m[1] if m else ""
        if platform=="tieba":
            m=re.search(r"/p/(\d+)",path)
            return platform,m[1] if m else ""
    return "",""


def public_row(row,expected=""):
    row=dict(row); source,thread=classify(row["url"])
    if expected and source!=expected:
        raise ValueError(f"采集链接不属于 {expected}，应在相应平台任务或普通 web 任务中导入")
    if source:
        row["source"]=source
        if thread: row["thread"]=thread
    return row


GROUP_RE=re.compile(r"(?:QQ\s*群|交流群|讨论群|群号|群号码)\s*[:：#：=\-（(\[【]?\s*([1-9]\d{4,11})(?!\d)",re.I)
INVITE_RE=re.compile(r"https://(?:qm\.qq\.com|jq\.qq\.com|qun\.qq\.com)/[^\s<>\"'，。；）]+",re.I)


def group_leads(row):
    """Extract explicitly published numbers and invites, never infer membership or validity."""
    text="\n".join(str(row.get(k) or "") for k in ("title","body"))
    numbers=list(dict.fromkeys(GROUP_RE.findall(text)))
    invites=list(dict.fromkeys(INVITE_RE.findall(text)))
    url=str(row.get("url") or "")
    if INVITE_RE.fullmatch(url): invites=list(dict.fromkeys([url,*invites]))
    return numbers,invites


def public_instruction(op,args):
    if op=="platform-search":
        platform=args["platform"]; domain=DOMAINS[platform]; q=args["query"]
        return {"query":q,"search_queries":[f"{q} site:{domain}",f"{q} 讨论 体验 site:{domain}"],
                "instruction":f"使用 Agent 自有联网工具查找 {platform} 的公开结果。按真实链接和原文导入，标记 snippet/post/comment；搜索摘要不等于全文。"}
    if op=="platform-read":
        return {"url":args["url"],"instruction":"访问指定公开页面；保留可读取的正文、评论、回复关系和采样范围。访问不到完整内容时导入已获得摘要并注明缺口。贴吧可另用 tieba-import 读取用户保存的 HTML 或导出 JSON。"}
    if op=="qq-discover":
        q=args["query"]
        return {"query":q,"search_queries":[f"{q} QQ群 群号",f"{q} QQ交流群",f"{q} QQ群 site:tieba.baidu.com",f"{q} QQ群 site:bilibili.com",f"{q} QQ群 site:zhihu.com"],
                "instruction":"搜索公开群推荐、公开邀请和群号。保留原始出处、发布时间及推荐理由，仅登记实际公开的信息；不自动入群，不宣称群仍活跃。"}
    return None

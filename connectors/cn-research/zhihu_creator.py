"""Use the pinned Zhihu Open Platform CLI for account-scoped reads."""
import json
import os
import re
import shutil
import subprocess
from urllib.parse import urlsplit
import community
import store_db as db


def request(args):
    node=shutil.which("node")
    cli=db.ROOT/"connectors/node_modules/@dawnswwwww/zhihu-cli/bin/zhihu.js"
    if not node or not cli.is_file():
        raise ValueError("请运行 setup-tools.cmd 安装知乎 CLI")
    secret=os.getenv("ZHIHU_SECRET")
    if not secret:
        raise ValueError("未配置 ZHIHU_SECRET，请运行 zhihu-setup")
    env={key:value for key,value in os.environ.items() if key.upper() in {
        "PATH","PATHEXT","SYSTEMROOT","WINDIR","USERPROFILE","LOCALAPPDATA","APPDATA",
        "HOMEDRIVE","HOMEPATH","TEMP","TMP","LANG","SYSTEMDRIVE","PROGRAMDATA"}}
    env["ZHIHU_ACCESS_SECRET"]=secret
    try:
        p=subprocess.run([node,str(cli),*args],env=env,cwd=db.ROOT,capture_output=True,
            timeout=25,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    except subprocess.TimeoutExpired:
        raise ValueError("知乎请求超时") from None
    if p.returncode:
        raise ValueError("知乎 CLI 请求失败，请检查密钥、作品归属、平台额度或网络")
    try:
        value=json.loads(p.stdout)
    except ValueError:
        raise ValueError("知乎 CLI 没有返回 JSON") from None
    if isinstance(value,dict) and value.get("Code") not in (None,0):
        raise ValueError("知乎 API 返错，请检查密钥、作品归属和平台额度")
    return {"data":value} if not isinstance(value,dict) else value


def own_url(ref):
    u=urlsplit(ref)
    if u.scheme in ("http","https") and u.hostname in ("www.zhihu.com","zhihu.com") and not u.username:
        if re.fullmatch(r"/(?:pin|zvideo)/\d{1,19}/?",u.path):
            return "https://www.zhihu.com"+u.path.rstrip("/")
    source,_,key,url,_=community.identify(ref)
    if source!="zhihu" or not key.startswith(("answer:","article:")):
        raise ValueError("需要本人知乎回答、文章、想法或视频的原始链接")
    return url


def own_detail(ref):
    return request(["creator","detail",own_url(ref)])


def own_comments(ref,offset=0,limit=20,order="score"):
    if not 0<=offset<=2**63-1 or not 1<=limit<=50 or order not in ("score","reverse","ascending"):
        raise ValueError("请检查页码、条数和评论排序")
    return request(["creator","comments",own_url(ref),"--offset",str(offset),
                    "--limit",str(limit),"--order",order])


def quota():
    return request(["quota"])

"""Command-line access to domestic research tools, with JSON on stdout."""
import argparse
from getpass import getpass
import json
from pathlib import Path
import re
import sys
import bili
import bili_reader
import community
import archives
import forums
import intake
import research
import international as world
import zhihu_creator
import domestic_reader as cnread
import importlib.metadata
import subprocess
import time
import sources
import store_db as s


def read_video(args):
    if "://" in args.ref:
        source, bv, _, _, part = community.identify(args.ref)
        if source != "bilibili":
            raise ValueError("请输入 B 站视频链接或 BV 号")
    else:
        bv, part = args.ref, 1
    return bili_reader.read(
        bv, part if args.part is None else args.part, args.sections, args.page,
        args.segment, args.root, args.language, args.sort,
    )


def set_zhihu_secret(_args):
    return configure_key("ZHIHU_SECRET", "知乎开放平台 Access Secret")


KEYS=("ZHIHU_SECRET","BOCHA_KEY","YOUTUBE_API_KEY","YOUTUBE_OAUTH_TOKEN",
      "REDDIT_CONTACT","REDDIT_ACCESS_TOKEN","REDDIT_CLIENT_ID",
      "REDDIT_CLIENT_SECRET","REDDIT_REFRESH_TOKEN")


def configure_key(name, label=None):
    raise ValueError("请通过一线千寻的账号设置授权，禁止写入明文凭据")


def environment():
    import imageio_ffmpeg
    binary = imageio_ffmpeg.get_ffmpeg_exe()
    result=subprocess.run([binary,"-version"],capture_output=True,encoding="utf-8",timeout=8,check=True)
    model=s.ROOT/"models"/"whisper-base"
    files=("config.json","model.bin","tokenizer.json","vocabulary.txt")
    return {"python":sys.version.split()[0],"database":str(s.DATA/"research.db"),
            "ffmpeg":{"executable":binary,"version":result.stdout.splitlines()[0]},
            "whisper":{"directory":str(model),"ready":all((model/file).is_file() for file in files)},
            "google_oauth":importlib.metadata.version("google-auth-oauthlib"),
            "bilibili":bili_reader.status(),"keys":sources.keys(),**world.status()}


def monitor(watch_loop):
    if not watch_loop:
        return {"updates":intake.tick(True)}
    while True:
        try:
            print(json.dumps({"updates":intake.tick()},ensure_ascii=False),flush=True)
            time.sleep(30)
        except KeyboardInterrupt:
            return None


def parser():
    root = argparse.ArgumentParser(description="国内平台调研工具")
    commands = root.add_subparsers(required=True)
    auth = commands.add_parser("status", help="检查本机连接器和登录状态")
    auth.set_defaults(run=lambda _: {"bilibili": bili_reader.status(), "keys": sources.keys(),**world.status(),**cnread.status()})
    commands.add_parser("doctor",help="检查本机运行环境、FFmpeg 和连接状态").set_defaults(run=lambda _: environment())
    config=commands.add_parser("configure",help="在本机隐藏输入密钥或配置值")
    config.add_argument("name",choices=KEYS)
    config.set_defaults(run=lambda a:configure_key(a.name))

    search = commands.add_parser("bili-search", help="搜索 B 站并登记线索")
    search.add_argument("keyword")
    search.add_argument("--page", type=int, default=1)
    search.set_defaults(run=lambda a: bili_reader.search(a.keyword, a.page))

    video = commands.add_parser("bili-read", help="读取视频的一组资料并入库")
    video.add_argument("ref", help="BV 号或完整视频链接")
    video.add_argument("--part", type=int)
    video.add_argument("--sections", nargs="*", choices=bili_reader.SECTIONS, default=bili_reader.SECTIONS)
    video.add_argument("--page", type=int, default=1, help="评论页码")
    video.add_argument("--segment", type=int, default=1, help="弹幕分段")
    video.add_argument("--root", default="", help="指定顶层评论编号后读取回复")
    video.add_argument("--language", default="", help="如 ai-zh")
    video.add_argument("--sort", choices=("hot", "time"), default="hot")
    video.set_defaults(run=read_video)

    batch = commands.add_parser("bili-batch", help="逐条读取 UTF-8 清单，每行一个 BV 号或链接")
    batch.add_argument("file", type=Path)
    batch.add_argument("--sections", nargs="*", choices=bili_reader.SECTIONS, default=bili_reader.SECTIONS)
    batch.set_defaults(run=lambda a: bili_reader.batch(a.file.read_text(encoding="utf-8-sig"), a.sections))
    download=commands.add_parser("bili-media",help="下载平台标记可下载且你有权保存的媒体")
    download.add_argument("bv")
    download.add_argument("--part",type=int,default=1)
    download.add_argument("--kind",choices=("video","audio"),default="video")
    download.add_argument("--quality",type=int,default=64)
    download.add_argument("--authorized",action="store_true")
    download.set_defaults(run=lambda a:bili_reader.media(a.bv,a.part,a.kind,a.quality,a.authorized))

    export = commands.add_parser("bili-export", help="导出本地视频资料为 JSONL")
    export.add_argument("bv")
    export.set_defaults(run=lambda a: sys.stdout.writelines(bili.export_rows(a.bv)))

    whale = commands.add_parser("whale-import", help="导入 Bili Whale debrief JSON 的视频简介和热评摘录")
    whale.add_argument("file", type=Path)
    whale.set_defaults(run=lambda a: bili_reader.store(
        list(bili_reader.whale(json.loads(a.file.read_text(encoding="utf-8-sig"))))))

    zh_auth = commands.add_parser("zhihu-setup", help="本机隐藏输入知乎开放平台 Access Secret")
    zh_auth.set_defaults(run=set_zhihu_secret)
    zh_search = commands.add_parser("zhihu-search", help="调用知乎开放平台搜索，可能计费")
    zh_search.add_argument("keyword")
    zh_search.set_defaults(run=lambda a: sources.refresh(a.keyword, "zhihu")[0])
    zh_answers = commands.add_parser("zhihu-answers", help="读取知乎问题回答摘要，可能计费")
    zh_answers.add_argument("question")
    zh_answers.add_argument("--offset", type=int, default=0)
    zh_answers.add_argument("--pages", type=int, default=1)
    zh_answers.set_defaults(run=lambda a: community.zh_answers(a.question, a.offset, a.pages))
    zh_web=commands.add_parser("zhihu-web-search",help="通过本机网页登录态搜索知乎")
    zh_web.add_argument("query")
    zh_web.add_argument("--offset",type=int,default=0)
    zh_web.add_argument("--limit",type=int,default=10)
    zh_web.set_defaults(run=lambda a:cnread.zhihu_search(a.query,a.offset,a.limit))
    zh_read=commands.add_parser("zhihu-web-read",help="读取知乎问题、回答、文章及回答评论")
    zh_read.add_argument("ref")
    zh_read.add_argument("--section",choices=("detail","answers","comments"),default="detail")
    zh_read.add_argument("--offset",type=int,default=0)
    zh_read.add_argument("--limit",type=int,default=10)
    zh_read.set_defaults(run=lambda a:cnread.zhihu_read(a.ref,a.section,a.offset,a.limit))
    commands.add_parser("zhihu-quota",help="查询知乎开放平台额度").set_defaults(run=lambda _: zhihu_creator.quota())
    own=commands.add_parser("zhihu-own",help="读取自己的完整创作")
    own.add_argument("ref")
    own.set_defaults(run=lambda a:zhihu_creator.own_detail(a.ref))
    own_comments=commands.add_parser("zhihu-own-comments",help="读取自己的创作下的评论")
    own_comments.add_argument("ref")
    own_comments.add_argument("--offset",type=int,default=0)
    own_comments.add_argument("--limit",type=int,default=20)
    own_comments.add_argument("--order",choices=("score","reverse","ascending"),default="score")
    own_comments.set_defaults(run=lambda a:zhihu_creator.own_comments(a.ref,a.offset,a.limit,a.order))

    tieba = commands.add_parser("tieba-search", help="搜索百度贴吧线索，需要 BOCHA_KEY")
    tieba.add_argument("keyword")
    tieba.set_defaults(run=lambda a: sources.refresh(a.keyword, "tieba")[0])
    tb_search=commands.add_parser("tieba-web-search",help="贴吧全文或指定吧内搜索")
    tb_search.add_argument("query")
    tb_search.add_argument("--forum",default="")
    tb_search.add_argument("--page",type=int,default=1)
    tb_search.add_argument("--limit",type=int,default=10)
    tb_search.set_defaults(run=lambda a:cnread.tieba_search(a.query,a.forum,a.page,a.limit))
    tb_latest=commands.add_parser("tieba-latest",help="读指定贴吧主题列表")
    tb_latest.add_argument("forum")
    tb_latest.add_argument("--page",type=int,default=1)
    tb_latest.add_argument("--limit",type=int,default=10)
    tb_latest.set_defaults(run=lambda a:cnread.tieba_latest(a.forum,a.page,a.limit))
    tb_read=commands.add_parser("tieba-web-read",help="读取贴吧主帖、楼层和楼中楼")
    tb_read.add_argument("ref")
    tb_read.add_argument("--page",type=int,default=1)
    tb_read.add_argument("--root",type=int,default=0)
    tb_read.add_argument("--limit",type=int,default=10)
    tb_read.set_defaults(run=lambda a:cnread.tieba_read(a.ref,a.page,a.root,a.limit))
    file_import = commands.add_parser("import-inbox", help="导入收件箱，含贴吧和论坛授权导出")
    file_import.set_defaults(run=lambda _: intake.scan())
    discover = commands.add_parser("discover", help="生成可手动打开的国内站点搜索链接")
    discover.add_argument("keyword")
    discover.set_defaults(run=lambda a: {"items": research.discovery(a.keyword)})

    forum_list = commands.add_parser("forums", help="查看配置的论坛")
    forum_list.set_defaults(run=lambda _: {"forums":forums.settings()})
    forum_latest = commands.add_parser("forum-latest", help="同步论坛列表或 RSS")
    forum_latest.add_argument("name")
    forum_latest.add_argument("--page", type=int, default=0)
    forum_latest.set_defaults(run=lambda a: forums.listing(a.name, a.page))
    forum_read = commands.add_parser("forum-read", help="同步 Discourse 主帖或回复")
    forum_read.add_argument("name")
    forum_read.add_argument("topic", type=int)
    forum_read.add_argument("--offset", type=int, default=0)
    forum_read.add_argument("--limit", type=int, default=20)
    forum_read.set_defaults(run=lambda a: forums.thread(a.name, a.topic, a.offset, a.limit))
    forum_search=commands.add_parser("forum-search",help="搜索论坛主题及命中摘要")
    forum_search.add_argument("name")
    forum_search.add_argument("keyword")
    forum_search.add_argument("--page",type=int,default=0)
    forum_search.set_defaults(run=lambda a:forums.search(a.name,a.keyword,a.page))
    archive_bili=commands.add_parser("archive-bili",help="新建可恢复的 B 站多页归档")
    archive_bili.add_argument("bv")
    archive_bili.add_argument("--parts",type=int,nargs="*",default=[1],help="不填默认 P1，传 --parts 后留空表示全部分 P")
    archive_bili.add_argument("--no-subtitles",action="store_true")
    archive_bili.add_argument("--comment-pages",type=int,default=5)
    archive_bili.add_argument("--reply-pages",type=int,default=2)
    archive_bili.add_argument("--reply-roots",type=int,default=20)
    archive_bili.add_argument("--danmaku-segments",type=int,default=0)
    archive_bili.set_defaults(run=lambda a:archives.create_bilibili(a.bv,a.parts,not a.no_subtitles,
        a.comment_pages,a.reply_pages,a.reply_roots,a.danmaku_segments))
    archive_batch=commands.add_parser("archive-bili-batch",help="从 UTF-8 视频清单批量建归档任务")
    archive_batch.add_argument("file",type=Path)
    archive_batch.add_argument("--no-subtitles",action="store_true")
    archive_batch.add_argument("--comment-pages",type=int,default=5)
    archive_batch.add_argument("--reply-pages",type=int,default=2)
    archive_batch.add_argument("--reply-roots",type=int,default=20)
    archive_batch.add_argument("--danmaku-segments",type=int,default=0)
    archive_batch.set_defaults(run=lambda a:archives.batch_bilibili(a.file.read_text(encoding="utf-8-sig"),
        not a.no_subtitles,a.comment_pages,a.reply_pages,a.reply_roots,a.danmaku_segments))
    archive_forum=commands.add_parser("archive-forum",help="新建 Discourse 主题归档，按楼层编号续传")
    archive_forum.add_argument("name")
    archive_forum.add_argument("topic",type=int)
    archive_forum.add_argument("--max-posts",type=int,default=5000)
    archive_forum.set_defaults(run=lambda a:archives.create_forum(a.name,a.topic,a.max_posts))
    archive_run=commands.add_parser("archive-run",help="继续一个归档任务")
    archive_run.add_argument("id",type=int)
    archive_run.add_argument("--steps",type=int,default=5)
    archive_run.set_defaults(run=lambda a:archives.run(a.id,a.steps))
    archive_queue=commands.add_parser("archive-run-pending",help="推进待执行的归档队列")
    archive_queue.add_argument("--jobs",type=int,default=5)
    archive_queue.add_argument("--steps",type=int,default=5)
    archive_queue.set_defaults(run=lambda a:archives.run_pending(a.jobs,a.steps))
    archive_status=commands.add_parser("archive-status",help="查看归档进度")
    archive_status.add_argument("id",type=int)
    archive_status.set_defaults(run=lambda a:archives.show(a.id))
    commands.add_parser("archive-list",help="列出归档任务").set_defaults(run=lambda _:archives.listing())
    commands.add_parser("sync-feeds",help="同步免费订阅").set_defaults(run=lambda _: {"items":sources.refresh()})
    local_search=commands.add_parser("search",help="搜索本地资料库")
    local_search.add_argument("query")
    local_search.add_argument("--source",default="")
    local_search.add_argument("--limit",type=int,default=20)
    local_search.set_defaults(run=lambda a:s.search(a.query,source=a.source,limit=a.limit))
    note=commands.add_parser("report",help="生成本地证据简报")
    note.add_argument("query")
    note.add_argument("--days",type=int,default=0)
    note.set_defaults(run=lambda a:research.run(a.query,days=a.days))
    watch=commands.add_parser("watch-add",help="保存本地关键词监控")
    watch.add_argument("query")
    watch.add_argument("--minutes",type=int,default=60)
    watch.set_defaults(run=lambda a:{"id":s.watch(a.query,a.minutes)})
    tick=commands.add_parser("watch-run",help="执行一次监控，可用 --loop 留在终端运行")
    tick.add_argument("--loop",action="store_true")
    tick.set_defaults(run=lambda a:monitor(a.loop))

    yt_search=commands.add_parser("youtube-search",help="搜索 YouTube 视频")
    yt_search.add_argument("query")
    yt_search.add_argument("--page",default="")
    yt_search.add_argument("--limit",type=int,default=20)
    yt_search.set_defaults(run=lambda a:world.youtube_search(a.query,a.page,a.limit))
    yt_feed=commands.add_parser("youtube-feed",help="读取公开频道的最新订阅，无需密钥")
    yt_feed.add_argument("channel")
    yt_feed.add_argument("--limit",type=int,default=15)
    yt_feed.set_defaults(run=lambda a:world.youtube_feed(a.channel,a.limit))
    yt_oembed=commands.add_parser("youtube-oembed",help="读取可嵌入公开视频的标题和频道，无需密钥")
    yt_oembed.add_argument("ref")
    yt_oembed.set_defaults(run=lambda a:world.youtube_oembed(a.ref))
    yt_video=commands.add_parser("youtube-videos",help="查询最多 50 个视频的简介和统计")
    yt_video.add_argument("ref",nargs="+")
    yt_video.set_defaults(run=lambda a:world.youtube_videos(a.ref))
    yt_comments=commands.add_parser("youtube-comments",help="读取一级评论或指定评论的回复")
    yt_comments.add_argument("ref",nargs="?",default="")
    yt_comments.add_argument("--parent",default="")
    yt_comments.add_argument("--page",default="")
    yt_comments.add_argument("--limit",type=int,default=50)
    yt_comments.add_argument("--order",choices=("time","relevance"),default="time")
    yt_comments.set_defaults(run=lambda a:world.youtube_comments(a.ref,a.parent,a.page,a.limit,a.order))
    yt_login=commands.add_parser("youtube-login",help="在浏览器授权有权编辑的 YouTube 字幕")
    yt_login.add_argument("client_file",type=Path)
    yt_login.set_defaults(run=lambda a:world.youtube_login(a.client_file))
    yt_captions=commands.add_parser("youtube-captions",help="查询授权视频的字幕轨道")
    yt_captions.add_argument("ref")
    yt_captions.set_defaults(run=lambda a:world.youtube_captions(a.ref))
    yt_caption=commands.add_parser("youtube-caption",help="读取已获编辑权限的字幕轨道")
    yt_caption.add_argument("track")
    yt_caption.add_argument("--format",choices=("vtt","srt","ttml"),default="vtt")
    yt_caption.set_defaults(run=lambda a:world.youtube_caption(a.track,a.format))

    rd_search=commands.add_parser("reddit-search",help="搜索批准范围内的帖子，或查看 subreddit 最新帖")
    rd_search.add_argument("query",nargs="?",default="")
    rd_search.add_argument("--subreddit",default="")
    rd_search.add_argument("--after",default="")
    rd_search.add_argument("--limit",type=int,default=25)
    rd_search.set_defaults(run=lambda a:world.reddit_listing(a.query,a.subreddit,a.after,a.limit))
    rd_read=commands.add_parser("reddit-thread",help="读取已获准帖子的讨论")
    rd_read.add_argument("ref")
    rd_read.add_argument("--limit",type=int,default=25)
    rd_read.add_argument("--sort",default="top")
    rd_read.set_defaults(run=lambda a:world.reddit_thread(a.ref,a.limit,a.sort))
    rd_more=commands.add_parser("reddit-more",help="展开 Reddit 接口返回的 more 编号")
    rd_more.add_argument("ref")
    rd_more.add_argument("ids",nargs="+")
    rd_more.set_defaults(run=lambda a:world.reddit_more(a.ref,a.ids))
    return root


def main():
    args = parser().parse_args()
    try:
        result = args.run(args)
    except (ValueError, TypeError, OSError, KeyError, subprocess.SubprocessError) as e:
        result = {"status": "error", "error": str(e)[:160]}
    if result is None:
        return 0
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(
        result.get("status") in {"error","login_required","partial","retry"}
        or result.get("ok") is False
        or bool(result.get("error") or result.get("errors") or result.get("invalid_lines") or result.get("unprocessed_lines"))
        or any(item.get("status") != "ok" for item in result.get("items", []) if "line" in item)
    )


if __name__ == "__main__":
    sys.exit(main())

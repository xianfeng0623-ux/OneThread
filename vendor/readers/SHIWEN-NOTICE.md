# 拾闻公开来源组件

本目录是拾闻桌面后台的局部依赖，不修改系统 Python。依赖版本与许可证随各自的 dist-info 目录保存。

- [telegram-agentcli](https://github.com/moeacgx/telegram-agentcli/tree/b45e49a44afb839c12aab9b3bcad64e91e9ffe22) 的客户端配置和 [telegram-cli](https://github.com/noexcs/telegram-cli/tree/738a909552a572f4bba34020fcef20b6a68fd7f4) 的扫码登录流程适配到 source_accounts.py。两者采用 Apache-2.0，附上游 LICENSE-agentcli.txt 和 LICENSE-tgcli.txt。拾闻使用用户自己的应用凭据、Windows DPAPI 和公开广播频道白名单，去掉 CLI、私聊、操作账号和发信功能。
- 使用 [Telethon](https://github.com/LonamiWebs/Telethon)、[yt-dlp](https://github.com/yt-dlp/yt-dlp)、[YouTube Transcript API](https://github.com/jdepoix/youtube-transcript-api) 和 [PRAW](https://github.com/praw-dev/praw)。V2EX 复用现有 Python 环境里的 [feedparser](https://github.com/kurtmckee/feedparser)。各平台返回的帖子和视频内容仍按原出处处理。


- Telegram 扫码使用当前应用目录的 qrcode 和 [Pillow](https://github.com/python-pillow/Pillow) 13.0.0 输出 PNG 图片，依赖适配 Windows x64 的 CPython 3.12。

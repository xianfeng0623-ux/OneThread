# 拾闻网页搜索

## 使用

1. 在「设置 → 来源与数据 → 网页搜索」勾选服务并填写对应密钥。只开一家即可。Grok 使用支持网页搜索的 Responses 接口。保存不会发起连通性测试。Tavily 支持英文逗号分隔的多个密钥。
2. 在「与拾闻对话 → 单次检索」选网页搜索和策略，也可以说「全网搜索 公开关键词」。单次检索可选择与本机课题对照。普通平台搜索保持原有范围。GitHub 公开 Issue、PR 和 Release 可直接粘贴到通用对话中读取，需要已启用 GitHub，无需五家搜索服务密钥。
3. 持续调查另需在这里打开「允许后台课题和预探索调用」，并在「跨平台来源与读取方式」勾选网页搜索。该权限将影响已启用的研究任务。查阅原文时按网页来源和类型区分标题、摘要、正文。启用正文提取时，所选服务会收到候选网址并可能收费。

快速按配置顺序尝试，深度并行调用各家。交叉验证会给已启用的服务分配不同检索词，只有一家时查两次。命中同页的不同搜索结果合并，网页摘要和标题不计独立印证。策略不保证结果正确。搜索服务、正文提取和模型按服务方规则各自计费。拾闻的探索次数与服务商的调用次数不同。

密钥在 runtime/web-search.dpapi 内由当前 Windows 用户加密。不会导入 DSH 配置，不会把密钥写到对话、命令行或浏览器存储。搜索结果内存缓存 8 分钟，改配置后清空。网页设置仅展示本次进程最近 12 次检索的调用概况，不含查询词。会话和课题本身按原有方式保留检索记录。清除密钥前取消勾选对应服务并关闭对应正文提取。

## 来源与适配

- [dsh-grok-search 0.4.5](https://github.com/Lain-in-coding/dsh-grok-search/tree/039a1c048cb74e62ed8bce25710771395750f8c6) 的 core 目录保留原样，随附 MIT LICENSE。沿用上游锁文件安装生产依赖，跳过生命周期脚本。运行时需 Node.js 22 或更高版本。
- [GrokSearch-rs](https://github.com/Episkey-G/GrokSearch-rs) Windows x64 0.1.26 采用上游指定的 npm 平台包，见 grok-package.json 和 LICENSE-grok。启动 Grok 请求前核对二进制 SHA-256。
- shiwen.mjs 复用原搜索适配器、MCP 客户端和 GitHub 阅读器。按请求启动隐藏的独立工作进程，隔离配置，执行完退出。web_search.py 对接拾闻现有检索、筛选、限时取消和 DPAPI。托管正文抽取分别使用 [Tavily Extract](https://docs.tavily.com/documentation/api-reference/endpoint/extract) 或 [Firecrawl Scrape](https://docs.firecrawl.dev/api-reference/endpoint/scrape)。
- 用 node --test vendor/dsh-search/offline.test.mjs 和 python -B -m unittest test_web_search test_chat_tools 运行隔离测试。测试使用假响应，不访问真实模型。

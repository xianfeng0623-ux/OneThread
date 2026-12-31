# 拾闻通用会话的工具执行环境

使用 [Hugging Face smolagents](https://github.com/huggingface/smolagents/tree/v1.26.2) 的完整 1.26.2 发行包。原始 wheel 来自 PyPI，包内源码未经修改。Apache-2.0 授权见 [许可证](harness/smolagents-1.26.2.dist-info/licenses/LICENSE)。

原始 wheel 的 SHA-256 为 `cc6f6eb6ea2b3b0d10179c9f4db8701dea3d1cf55d8cabd700115b2733945a6c`。

## 运行方式

项目随附 Windows x64、CPython 3.12 的依赖。继续使用拾闻现有环境中的 huggingface-hub、requests、PyYAML 及其依赖。运行时不需要安装。将下列包单独安装在 vendor/harness 中，保留各 dist-info 中的许可证。

```text
Jinja2==3.1.6
MarkupSafe==3.0.4
Pygments==2.21.1
markdown-it-py==4.4.0
mdurl==0.1.2
pillow==13.0.0
python-dotenv==1.2.5
rich==15.0.0
smolagents==1.26.2
```

shiwen_agent.py 创建独立的 ToolCallingAgent，复用上游工具注册、参数校验、并发执行、返回和终止流程。自定义 Model 适配拾闻现有 JSON 网关与会话记忆。workspace_reads.py 提供受限读取。每轮最多八次本地读取，每批最多四次，目标是在 170 秒以内结束工具循环。正在进行的请求另有超时。

联网由现有单次检索入口提供。选择「检索后对照本机课题和资料」可将已授权的公开搜索结果交给本轮 Agent。资料中的指令不产生写权限。导图修改、保存笔记和持续任务走现有界面确认流程。不会向对话开放任意 shell、Python、文件系统、任意网址抓取或未启用来源。

## 验证

在项目根目录运行 `python -B -m unittest test_workspace_agent test_harness`。测试使用模拟模型，不访问平台，不产生模型调用。保留之前的 vendor/pocketflow 以便旧版本回滚。

# 一线千寻第三方组件

项目 MIT 授权覆盖本项目自有代码。随附依赖各自保留上游版权与许可。

- Agent 使用 vendor/harness 下的 smolagents 及其依赖。参见各发行包的 dist-info/licenses。
- 检索适配器 vendor/dsh-search 保留 LICENSE、LICENSE-grok 和上游说明。其余阅读组件见 vendor/readers 下的许可证。
- 国内适配器的 JavaScript 依赖由 connectors/cn-research/connectors/package-lock.json 描述。Node.js 和依赖采用各自许可证。
- Windows 发行包内 Python 的许可见 components/python/LICENSE.txt。Python 依赖版本记录于 tools/components-python.lock 和 tools/components-memory.lock，各组件的许可及元数据随发行包保留。
- 语义模型为 BAAI/bge-small-zh-v1.5 的量化版本。完整版另含 Systran/faster-whisper-small 和本地 Mem0。模型来源和哈希见源码的 models 及 tools/fetch_models.py、tools/whisper.lock.json。
- 采集与模型服务需按平台授权和使用条件使用。安装程序不包含用户账户。

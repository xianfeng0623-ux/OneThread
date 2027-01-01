# 一线千寻 · OneThread

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Platform: Windows x64](https://img.shields.io/badge/Platform-Windows%20x64-blue.svg)](#从源码运行--development)

**一线千寻（OneThread）** 是一个本地运行的「知识世界」研究工具：把研究任务组织成可探索的知识地图与调查路径，支持接入你自己的模型服务（OpenAI 兼容接口），资料保存在本机，联网检索和外部模型调用会向所选服务发送必要内容。

**OneThread** is a local-first "knowledge world" research tool. It turns research tasks into explorable knowledge maps and investigation paths, lets you connect your own model service (OpenAI-compatible API), and stores research locally and sends requests to the services you enable.

---

## 功能 / Features

- **研究空间**：按主题分空间管理研究任务、知识库与「今日」变化。
- **探索路径**：把一次调查展开成可回放的路径，支持时间轴、倍速与单条路线回放。
- **知识地图 / 星盘**：地图与星盘视图，滚轮缩放逐层查看，可高亮单个分支。
- **模型接入**：接入你自己的服务（Base URL + API Key），按角色/环节分配模型；支持离线演示模式（无需密钥）。
- **多来源**：可启用的来源与授权账号分别管理。
- **本地优先**：资料、密钥、研究任务都存本机；安装包不携带开发者的私人数据。
- **声音与动效**：主音量/音效音量、夜间静音、场景环境声等可分别配置。

- **Research spaces** — manage tasks, knowledge base and "today" changes per topic.
- **Exploration paths** — replayable investigation routes with timeline, speed control and single-route replay.
- **Knowledge map / star map** — zoomable layered views with per-branch highlight.
- **Bring your own model** — connect an OpenAI-compatible service (Base URL + API Key); an offline demo mode works without any key.
- **Multiple sources** — enable sources and manage authorized accounts separately.
- **Local-first** — data, keys and tasks stay on your machine; installers ship no personal developer data.
- **Sound & motion** — separate master/SFX volume, night-time mute and per-scene ambience.

---

## 下载 / Download

[跟着一个问题认识一线千寻](docs/first-research.md) · [Windows 自动检查](https://github.com/xianfeng0623-ux/OneThread/actions/workflows/ci.yml) · [正式发行记录](https://github.com/xianfeng0623-ux/OneThread/releases) · [更新记录](CHANGELOG.md)

**请确认发行页的 Assets 中确实有安装程序。** 从 1.1.0 及以前版本升级，请手动安装一次带更新公钥的新版。个人空间的「设置 → 版本与组件」支持每天检查、手动检查、自动下载变化的文件，安装仍需用户确认。早期版本可能只列出 SHA256.txt 和 GitHub 自动生成的源码压缩包。校验文件和源码压缩包都不能直接安装。候选版通过验证及维护者确认后才会发布。

- 标准版文件名以 standard-x64.exe 结尾，包含本地语义检索与平台连接组件。
- 完整版以 full-x64.exe 结尾，另含本地语音转写和 Mem0 环境。
- 启用了发行签名的版本还提供 online-x64.exe。它会验证清单并保存标准安装包，完成后需自行打开。
- Windows 10/11 x64，需要 Edge。安装前预留至少 4 GB，升级和保留回退版本需要额外空间。先备份重要资料，再从托盘退出。

Check the release assets for an actual Windows installer. Some early releases only contain a checksum. Source archives require the developer setup below.

![使用合成数据展示的知识星盘](docs/atlas-demo.png)

## 从源码运行 / Development

准备 Git、Windows x64、PowerShell 7、Python 3.12 x64、Node.js 24 和 Microsoft Edge。下载依赖需要联网，基础测试使用合成数据，无需模型密钥。

```powershell
git clone https://github.com/xianfeng0623-ux/OneThread.git
Set-Location OneThread
./scripts/setup.ps1
./scripts/dev.ps1 -Preview
```

使用 `./scripts/dev.ps1` 打开开发空间。加 `-Slot 2` 可指定独立端口组。要用本地语音转写或生成完整安装包，先运行 `./scripts/setup.ps1 -Full`。依赖由当前工作区管理，切勿把正式用户目录复制到代码仓库。

- [开发与多 Agent 协作](CONTRIBUTING.md) · [工程结构和决策](docs/architecture.md) · [隐私与安全反馈](SECURITY.md)
- [构建、验收、签名与回退](docs/release.md) · [第三方组件](THIRD_PARTY_NOTICES.md)

## 使用说明 / Usage

1. 安装后从开始菜单启动「一线千寻」。
2. **新手模式**接入模型后直接在「研究」里提出自己的问题，查看导图和探索路径，暂停后浏览知识库和今日。真实模型调用可能收费。「设置 → 研究额度」管理每日额度，导图底部「额度与条件」管理单题限制。
3. **高级模式**直接进入主界面；可在「设置 → 使用引导」切换到「离线演示」（无需模型密钥）。
4. 主界面向上滚动进入「今日」，向下滚动进入「知识地图」。
5. 模型接入：「设置 → 模型与 Agent」→ 填写服务名、Base URL、API Key → 获取模型 → 保存接入。

完整说明见 [使用说明.md](使用说明.md)。

1. After installing, launch "一线千寻" from the Start menu.
2. **Beginner mode** walks you through connecting a model, choosing sources, and observing the exploration path. Real model calls may incur charges.
3. **Advanced mode** goes straight to the main screen; switch to **Offline demo** (no key needed) in Settings → Guide.
4. Scroll up on the main screen for "Today", down for the "Knowledge Map".
5. Model setup: Settings → Models & Agents → fill in service name, Base URL and API Key → fetch models → save.

---

## 开源协议 / License

本项目基于 [MIT License](LICENSE) 开源，版权归「一线千寻」所有。
This project is licensed under the [MIT License](LICENSE), Copyright (c) 2026 一线千寻 (OneThread).

`vendor/` 下的第三方库各自遵循其原有许可证，详见对应目录内的 LICENSE 文件。
Third-party libraries under `vendor/` retain their own licenses; see the LICENSE files in each subdirectory.

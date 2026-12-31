# 一线千寻 · OneThread

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Platform: Windows x64](https://img.shields.io/badge/Platform-Windows%20x64-blue.svg)](#运行环境--requirements)

**一线千寻（OneThread）** 是一个本地运行的「知识世界」研究工具：把研究任务组织成可探索的知识地图与调查路径，支持接入你自己的模型服务（OpenAI 兼容接口），所有数据保存在本机，不上传云端。

**OneThread** is a local-first "knowledge world" research tool. It turns research tasks into explorable knowledge maps and investigation paths, lets you connect your own model service (OpenAI-compatible API), and keeps all data on your own machine.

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

最新安装包见 [Releases](https://github.com/<your-username>/OneThread/releases)（Windows x64，约 777 MB）。

Grab the latest installer from [Releases](https://github.com/<your-username>/OneThread/releases) (Windows x64, ~777 MB).

> 安装程序未做数字签名，可用同目录的 `SHA256.txt` 校验下载完整性。
> The installer is not code-signed; verify the download with the `SHA256.txt` in the same release.

---

## 运行环境 / Requirements

| 组件 | 版本 / 说明 |
|---|---|
| 系统 | Windows 10 / 11 x64（带 Microsoft Edge） |
| 磁盘 | 至少 2 GB 可用空间 |
| Python | 3.12（安装包内置 `components/python`） |
| Node.js | 24.x（安装包内置 `components/node`） |
| 模型 | 可选，OpenAI 兼容接口 |

> 仓库**不包含** `components/` 与 `runtime/`（运行环境与本地数据），请从 Release 安装，或按下文自行准备依赖。
> The repository **excludes** `components/` and `runtime/` (runtime environments and local data). Use the Release installer, or prepare dependencies yourself as described below.

### 从源码运行 / Run from source

1. 准备 Python 3.12 与 Node.js 24，并安装依赖：
   ```powershell
   python -m pip install -r requirements-mem0.txt
   ```
   `vendor/` 内已附带 `dsh-search`、`harness`、`pocketflow`、`readers` 等第三方运行库，无需额外安装。

2. 开发模式直接启动桌面端（默认监听 `127.0.0.1:18741`）：
   ```powershell
   python desktop.py
   ```

3. 运行测试：
   ```powershell
   python -B -m unittest discover -p "test_*.py"
   ```

1. Prepare Python 3.12 and Node.js 24, then install dependencies:
   ```powershell
   python -m pip install -r requirements-mem0.txt
   ```
   Third-party runtime libraries (`dsh-search`, `harness`, `pocketflow`, `readers`) are bundled under `vendor/`.

2. Start the desktop app in development mode (listens on `127.0.0.1:18741`):
   ```powershell
   python desktop.py
   ```

3. Run tests:
   ```powershell
   python -B -m unittest discover -p "test_*.py"
   ```

---

## 目录结构 / Project layout

```
.
├── desktop.py            # 桌面端入口 / desktop entry
├── qianxun.py            # 发布版入口 / release entry
├── build.py              # 前端页面构建 / UI bundling
├── install_layout.py     # 安装路径布局 / install layout
├── *.py                  # 后端模块 / backend modules
├── *.js *.css *.html     # 前端界面 / frontend
├── models/               # 本地向量模型（bge-small-zh） / local embedding model
├── vendor/               # 第三方运行库 / bundled third-party libraries
├── tools/                # 打包与校验脚本 / build & release tooling
├── test_*.py             # 单元测试 / unit tests
├── README.md
├── LICENSE
└── .gitignore
```

`components/`（node/python/edge 等运行环境）与 `runtime/`（缓存、数据库、DPAPI 凭据）**不入库**，由安装包或本机环境提供。

`components/` (bundled node/python/edge runtimes) and `runtime/` (caches, databases, DPAPI credentials) are **not tracked**; they come from the installer or your local setup.

---

## 使用说明 / Usage

1. 安装后从开始菜单启动「一线千寻」。
2. **新手模式**会引导接入模型、选择来源、提出自己的问题，再观察实际探索路径。真实模型调用可能收费。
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

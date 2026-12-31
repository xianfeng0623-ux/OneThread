# 工程结构和关键决定

| 区域 | 入口 | 职责 |
|---|---|---|
| 启动与隔离 | packaging/Launcher.cs、qianxun.py、desktop.py、install_layout.py、knowledge_spaces.py | 桌面启动、本机服务、通道与空间路径 |
| 界面 | shell.html、build.py、app/frontend | 用显式资源顺序合成页面。地图在 maps.js，交互和设置通过 actions.js 与各模块注册 |
| 研究与协作 | shiwen_agent.py、agent_models.py、vendor/harness | 模型选择、工具、角色，会话与调查授权各自管理 |
| 资料来源 | connectors、live_sources.py、web_search.py | 国内外来源、字幕、转写、检索，凭据仅由授权的本地身份提供 |
| 知识 | taxonomy.py、semantic_index.py、memory_bridge.py | 分类、BGE 召回和可选 Mem0 经验检索，原始证据和任务状态由应用保存 |
| 更新 | app/updater、app/frontend/updates.js、packaging/Switch.cs | 校验、组件差异、隔离准备、程序切换和恢复 |

## 兼容边界

1. 探索路径按实际调查顺序记录。知识地图按分类组织。研究导图表达问题与解决方案。三者可引用同一材料，修改显示结构不能抹去来源。
2. 寻迹和巡游各有预算。移交沿用证据、问题和原始位置。普通对话、手工暂停和自然结束需可区分。
3. 研究状态与资料独立于发行程序。稳定版沿用 OneThread 数据目录，Beta 使用 OneThreadBeta，源码使用每个工作树各自的 runtime。禁止回退到其他项目的接口和账号。
4. 前端资源和平台适配器先独立归位。已有 Python 入口保留，避免一次批量改名打断调用方。新增能力优先放入 app 子模块，由旧入口转接。
5. 内置依赖保留许可证。大型第三方库用固定版本安装，避免把宿主机的虚拟环境、安装路径和测试凭据收进仓库。模型文件单独校验。
6. 用户只在设置中决定更新策略。发布清单用独立发行公钥验证，组件通过哈希核验。模型 API Key、GitHub 用户令牌和平台会话不参与更新。

## 后续维护

优先跟踪 Windows 回归耗时、大图交互、组件体积和升级保真。继续按领域拆分根目录模块，拆分前固定公开接口与测试。下一次变更数据格式前补齐旧版本样本恢复检查。发行密钥轮换需先用现有信任链交付新的公钥或人工核验完整安装包。

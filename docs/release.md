# Windows 构建与发布手册

## 本地候选包

使用干净的任务工作树、Windows x64、PowerShell 7、Python 3.12、Node 24、Edge、.NET Framework 4 编译器和 NSIS 3。固定依赖和模型版本分别记录在 tools 下的 lock 文件中。所有输出放在仓库之外的全新目录，避免混入旧产物。

```powershell
./scripts/setup.ps1 -Full
./scripts/test.ps1
$python = '.venvs/python/Scripts/python.exe'
$nsis = Join-Path ${env:ProgramFiles(x86)} 'NSIS/makensis.exe'
$work = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
$out = Join-Path $work 'candidate'
& $python -B -X utf8 tools/delivery.py "$work/staging" $out $nsis --channel beta
& $python -B -X utf8 tools/smoke_install.py $out
```

标准版包含程序、运行时、阅读库、适配器、Node 和语义模型。完整版另含语音和 Mem0。构建先检查 Git 索引，再验证发行环境、首次启动、重启、语义模型、记忆和采集入口。安装验证使用临时自定义目录，逐文件校验两种安装包并运行隔离启动探针，不写默认快捷方式。

## 仓库自动化

- Windows checks 随推送和 PR 自动运行，只有读取代码权限。建议在仓库规则中将 privacy 和 windows 设为 main 必需检查，关闭强推和删除。评审发布工作流、依赖锁和更新验证逻辑的变化。
- Windows candidate 只能手动从 main 启动，默认 beta，draft 默认关闭。无发行配置时只生成离线测试包，不能在线更新。候选附件保留 5 天，公共仓库的 Actions 附件应视为公开内容。禁止上传任何本机环境快照。
- 正式准备时由维护者创建发行专用 RSA 密钥，3072 或 4096 位，公钥指数 65537。仓库变量 OT_UPDATE_PUBLIC 保存大端模数的 Base64。**只使用专门创建的发行材料**。私钥不得写入仓库、命令行、普通开发电脑的工作目录或日志。
- 由维护者配置 release-approval 环境，仅允许受保护 main，设置必需审核人，确认安全后在该环境设置 OT_SIGN_PRIVATE，值为 PEM 私钥字节的 Base64。禁止把它配置成对普通工作流可见的仓库密钥。未配置时签名失败并阻止草稿。
- 勾选 draft 后，隔离作业复核版本、组件、校验和与内置公钥，签署 updates.json，再通过 GitHub CLI 创建草稿。没有自动发布步骤。请核对全部文件、变更记录、目标提交、授权和许可。另行取得维护者确认后才能手动发布。清单签名不等同于 Windows Authenticode，未做代码签名的安装包可能显示未知发布者。
- 稳定版标签为 v 加 VERSION，发布后按需指定为 latest。Beta 依赖固定 beta 标签，仅作为预发行。旧 beta 存在时工作流不会覆盖，先由维护者处理旧版或使用独立测试仓库。已发布的稳定版禁止原位替换。
- 上传失败时核对现有 **草稿** 的标签和资产列表，使用 GitHub Release 的附件重试缺失项目。不要把安装器提交到 Git，不覆盖或发布旧版。核对 SHA256.txt 和所有清单引用，再进行干净安装、上版升级和回退复核。

## 用户更新和恢复

从没有更新功能的旧版升级，先备份数据、从托盘退出，用完整的目标安装程序升级。以后在设置里选择版本与组件，可手动检查、每天提醒或自动下载。标准版与完整版在同一通道共享数据，Beta 单独保存。仅对带内置公钥的安装版启用联网更新。

发行根地址默认是 GitHub Releases。镜像需提供相同的 latest/download/updates.json、download/v版本号/组件名 和 download/beta/ 路径，不接受 URL 凭据或参数。客户端验签后通过 HTTP Range 读取已装组件的 ZIP 目录，按文件长度和 CRC 初筛可复用文件，只下载新增、变化或缺失文件的压缩区间。每个区间均可断点续传。新选装的组件首次下载整包。镜像不支持精确范围时，客户端列出需要整包下载的组件，暂停自动下载，等待用户确认。检查流量包含签名清单和目录，界面另列更新内容大小。

构建时保持 delivery.compress 的有序 ZIP32 格式，不加额外字段或数据描述符。CRC 只用于减少下载。切换前独立组装目标目录，逐文件计算 SHA-256，完整路径和哈希表必须匹配发行签名中的文件树摘要。旧版客户端仍按组件获取 ZIP，需先升级一次才能使用文件级下载。

保存工作、退出其他空间后才确认切换。升级时保留上一版程序，启动探针失败时尝试恢复。程序回退不会回滚数据，数据库不兼容时应使用升级前备份。卸载后用户数据另行保留。

## 每次发布前的人工检查

使用全新 Windows 用户、真实旧版的脱敏样本和隔离的测试发行源，检查无网络、损坏下载、磁盘不足、重启、旧链接、任务栏身份、可选组件、系统托盘、暂停状态和版本回退。首次公开发行前确认第三方许可及 Windows 信任提示。正式服务的付费调用与账号授权需要单独确认。

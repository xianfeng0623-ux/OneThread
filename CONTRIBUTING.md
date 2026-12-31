# 开发与多 Agent 协作

使用 PowerShell 7。将仓库放在较短的路径，避免 Windows 的长路径问题。在主仓库创建任务工作树。

```powershell
git fetch origin
./scripts/worktree.ps1 -Task atlas-labels -Base origin/main
Set-Location ../OneThread-worktrees/atlas-labels
./scripts/setup.ps1
./scripts/dev.ps1 -Preview -Slot 3
```

每个任务拥有独立的源文件、依赖、runtime 与临时空间。端口组默认按工作目录计算，冲突时显式选用不同的 1–79。避免多个 Agent 同时改动公共入口、发行工作流和数据迁移。先在任务中写清负责的文件、接口约定、验收办法和依赖顺序。优先增加独立模块，在接口稳定后由一个负责人合并入口。

## 本地验证

```powershell
./scripts/test.ps1 -Module @('test_harness','test_decision_agent','tests.test_updates')
./scripts/test.ps1
git status --short
git add -- <已核对的文件>
python -B tools/privacy.py --staged
git diff --cached --stat
```

- 离线测试覆盖本机假模型、工具多轮调用、权限、预算、跨空间隔离、来源定位、星图、桌面首启、更新验签和组件拆装。测试环境需要 Edge。
- 合成星图的启动耗时和宽度由 tests/test_visual.py 检查。设置进程变量 `OT_CAPTURE_DEMO=1` 并单独运行该测试，会把截图写到 `.work/demo.png`。人工核对再选入文档。耗时包括 700 ms 等待，不等于帧率。
- 可选真实模型评估应单独授权，使用专门的测试服务与合成题，限定调用次数。对比工具执行成功率、来源可追溯性、重复路线、耗时和费用。公共 CI 不使用真实密钥。
- 提交仅包含当前任务。推送自己的分支，在 PR 附上测试和迁移说明。两个检查均通过后由维护者合并，禁止强推主分支。其他 Agent 以最新 origin/main 新建工作树。

仅在获准使用本机模型网关时，可手动运行 `python tools/evaluate_model.py --allow-paid --port 端口号 --model 模型名 --calls 1`。只访问指定的回环端口，不带密钥，每次 1–3 个合成问题，不重试。网关上游可能收费。它只测模型回答，工具链仍由 test_harness 等自动测试覆盖。

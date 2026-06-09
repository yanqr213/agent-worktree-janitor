# Report Schema / 报告结构

## 中文

JSON 报告默认写入 `janitor-plan.json`。顶层字段：

- `root`：被扫描的工作区根目录。
- `summary`：总量、风险分、退出码和统计信息。
- `findings`：文件级清理候选。
- `worktrees`：git worktree 风险项。
- `warnings`：面向 reviewer 的摘要警告。

文件 finding 字段：

- `path`：相对工作区路径。
- `kind`：`cache`、`build`、`report`、`large-untracked`、`stale-untracked`、`kept`。
- `action`：`delete`、`review`、`keep`。
- `risk`：`low`、`medium`、`high`。
- `score`：0 到 100 的局部风险分。
- `size_bytes`：文件大小。
- `age_days`：根据 mtime 计算的年龄。
- `reason`：规则说明。
- `tracked_state`：来自 `git status --porcelain` 的状态。

worktree finding 字段：

- `path`：worktree 路径。
- `branch`：分支名。
- `head`：HEAD 哈希。
- `state`：`active`、`prunable`、`missing`、`detached`、`bare`。
- `action`：`review` 或 `prune`。
- `risk`：风险等级。
- `score`：局部风险分。
- `reason`：规则说明。

JUnit 报告只把 `high` 风险项转成 failure，方便 CI 页面突出最需要人工确认的问题。

Bash 与 PowerShell 脚本报告：

- `cleanup-plan.sh`：Bash 命令计划。
- `cleanup-plan.ps1`：PowerShell 命令计划。
- 只为 `action=delete` 的文件 finding 和 `action=prune` 的 worktree finding 生成候选命令。
- 文件删除命令默认以 `#` 注释；`git worktree prune` 也包含 `--dry-run` 和注释掉的正式命令。
- 已跟踪改动和包含换行的路径只输出手动处理提示。

## English

The JSON report is written to `janitor-plan.json` by default. It contains:

- `root`: scanned workspace root.
- `summary`: counts, risk score, exit code, and totals.
- `findings`: file cleanup candidates.
- `worktrees`: git worktree findings.
- `warnings`: reviewer-facing summary warnings.

File findings include `path`, `kind`, `action`, `risk`, `score`, `size_bytes`, `age_days`, `reason`, and `tracked_state`.

Worktree findings include `path`, `branch`, `head`, `state`, `action`, `risk`, `score`, and `reason`.

The JUnit report turns only `high` risk findings into failures so CI highlights the most important review items.

Bash and PowerShell script reports:

- `cleanup-plan.sh`: Bash command plan.
- `cleanup-plan.ps1`: PowerShell command plan.
- Candidate commands are generated only for `action=delete` file findings and `action=prune` worktree findings.
- File delete commands are commented out with `#`; `git worktree prune` includes a dry run plus a commented final command.
- Tracked changes and paths containing line breaks are marked for manual handling.

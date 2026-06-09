# Changelog / 变更记录

## 中文

本项目遵循语义化版本号。当前版本仍在 `0.x` 阶段，CLI 和 JSON 报告字段会尽量保持稳定。

### 0.3.0 - 2026-06-10

- 新增 `--collect-git` 只读采集模式，可自动运行 `git status --porcelain` 与 `git worktree list --porcelain`。
- 新增 `summary`/`brief`/`pr` 报告格式，生成适合 PR、CI step summary 和 agent 交接的短清理摘要。
- `all` 报告格式现在包含 `janitor-summary.md`。
- 扩展测试覆盖 git 采集成功/失败路径、summary 报告、CLI collect 模式和格式别名。
- 更新 README、CI smoke 和版本信息。

### 0.2.0 - 2026-06-09

- 新增 Bash 与 PowerShell 清理命令计划报告：`--formats bash,powershell`。
- 新增 `scripts` 格式别名，同时生成 `cleanup-plan.sh` 和 `cleanup-plan.ps1`。
- 所有破坏性命令默认保持注释，便于 reviewer 逐行确认后手动解注释。
- 对已跟踪改动和包含换行的路径只输出手动处理提示，不生成删除命令。
- 更新 README、CI 文档、agent playbook、报告 schema 与 GitHub Actions smoke 测试。

### 0.1.0 - 2026-06-08

- 首次公开版本。
- 支持扫描 AI agent 工作区中的缓存、构建产物、报告、临时输出、大型未跟踪文件和过期未跟踪文件。
- 支持解析 `git status --porcelain` 与 `git worktree list --porcelain` 文本。
- 支持识别 prunable、缺失路径、临时 agent 分支 worktree。
- 支持 Markdown、JSON、JUnit 三种报告。
- 支持 CI 风险分阈值和 `--no-fail` 报告模式。
- 提供 80 个标准库 unittest，覆盖配置、解析、扫描、计划、报告和 CLI。

## English

This project follows semantic versioning. The CLI and JSON report shape are intended to stay stable during the `0.x` phase where practical.

### 0.3.0 - 2026-06-10

- Added `--collect-git`, a read-only collection mode for `git status --porcelain` and `git worktree list --porcelain`.
- Added `summary`/`brief`/`pr` report formats for pull requests, CI step summaries, and agent handoffs.
- The `all` format now includes `janitor-summary.md`.
- Expanded tests for git collection, summary reports, CLI collect mode, and format aliases.
- Updated README, CI smoke coverage, and version metadata.

### 0.2.0 - 2026-06-09

- Added Bash and PowerShell cleanup command plan reports via `--formats bash,powershell`.
- Added the `scripts` alias to write both `cleanup-plan.sh` and `cleanup-plan.ps1`.
- Destructive commands stay commented out by default so reviewers can approve lines before manual execution.
- Tracked changes and paths containing line breaks are marked for manual handling instead of receiving delete commands.
- Updated README, CI docs, agent playbook, report schema, and GitHub Actions smoke coverage.

### 0.1.0 - 2026-06-08

- Initial public release.
- Scans AI-agent workspace leftovers such as caches, build artifacts, reports, temporary outputs, large untracked files, and stale untracked files.
- Parses `git status --porcelain` and `git worktree list --porcelain` text.
- Identifies prunable, missing, and temporary agent-branch worktrees.
- Writes Markdown, JSON, and JUnit reports.
- Supports CI risk thresholds and `--no-fail` report-only mode.
- Ships 80 standard-library unittest cases covering configuration, parsing, scanning, planning, reporting, and CLI behavior.

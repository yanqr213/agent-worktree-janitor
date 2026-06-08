# Changelog / 变更记录

## 中文

本项目遵循语义化版本号。当前版本仍在 `0.x` 阶段，CLI 和 JSON 报告字段会尽量保持稳定。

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

### 0.1.0 - 2026-06-08

- Initial public release.
- Scans AI-agent workspace leftovers such as caches, build artifacts, reports, temporary outputs, large untracked files, and stale untracked files.
- Parses `git status --porcelain` and `git worktree list --porcelain` text.
- Identifies prunable, missing, and temporary agent-branch worktrees.
- Writes Markdown, JSON, and JUnit reports.
- Supports CI risk thresholds and `--no-fail` report-only mode.
- Ships 80 standard-library unittest cases covering configuration, parsing, scanning, planning, reporting, and CLI behavior.

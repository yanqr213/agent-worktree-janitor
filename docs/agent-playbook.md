# Agent Playbook / 智能体协作手册

## 中文

当多个 Codex、Claude Code、Cursor 或自研 agent 同时改一个仓库时，最容易留下这些东西：

- 构建目录、缓存目录、测试报告。
- 大型未跟踪文件，例如导出的数据集、截图、日志包。
- 已经 prunable 的 git worktree。
- 旧 agent 分支对应的临时 worktree。

推荐流程：

1. agent 完成任务后运行 `agent-worktree-janitor --no-fail`。
2. 把 `reports/janitor-plan.md` 放进交付说明或 PR 描述。
3. 如果需要具体命令，使用 `--formats scripts` 并上传 `cleanup-plan.sh` / `cleanup-plan.ps1`。
4. 人类 reviewer 只需要重点看 `high` 和 `medium` 风险项。
5. 真正删除文件或执行 `git worktree prune` 前，单独确认 keep list。
6. 发布前再跑一次不带 `--no-fail` 的严格检查。

不要让 agent 直接根据报告执行删除。这个项目刻意只做计划，不做破坏性操作。
脚本报告里的删除命令默认注释，适合 reviewer 逐行解注释，而不是自动运行。

## English

Recommended agent workflow:

1. Run `agent-worktree-janitor --no-fail` after an agent task.
2. Attach `janitor-plan.md` to the delivery note or pull request.
3. Use `--formats scripts` when reviewers want concrete `cleanup-plan.sh` / `cleanup-plan.ps1` command plans.
4. Review `high` and `medium` risk items first.
5. Confirm the keep list before deleting files or pruning worktrees.
6. Run strict mode before publishing.

The tool intentionally stops at planning. Destructive cleanup should remain a reviewed human action.
Script report commands are commented out by default so reviewers can uncomment only accepted lines.

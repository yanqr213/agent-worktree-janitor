# Contributing / 贡献指南

## 中文

谢谢你愿意改进 `agent-worktree-janitor`。这个项目的核心原则是：**先生成可审阅计划，不执行破坏性清理**。

适合贡献的方向：

- 增加新的工作区清理规则，例如更多语言生态的缓存或构建目录。
- 改进 `git status`、`git worktree` 文本解析兼容性。
- 扩展报告字段，但需要保持 JSON 字段向后兼容。
- 增加 CI、agent 交付、代码审查流程中的使用示例。
- 补充真实但脱敏的 fixtures。

开发流程：

```bash
python -m pip install -e .
PYTHONPATH=src python -m unittest discover -s tests -v
PYTHONPATH=src python -m agent_worktree_janitor \
  --root examples/workspace \
  --git-status-file examples/git-status.txt \
  --worktree-file examples/worktrees.txt \
  --config examples/janitor.config.json \
  --out reports \
  --formats markdown,json,junit \
  --no-fail
```

提交前请确认：

- 不提交真实客户路径、密钥、私有日志或机器本地产物。
- 不新增会自动删除文件或执行 `git worktree prune` 的行为。
- 新规则有测试覆盖，并在 README 或 docs 中说明。
- 中文说明优先，英文说明保持完整。

## English

Thanks for improving `agent-worktree-janitor`. The core principle is: **create a reviewable cleanup plan first; do not perform destructive cleanup**.

Good contribution areas:

- New cleanup rules for language-specific caches and build outputs.
- Better compatibility for `git status` and `git worktree` text parsing.
- Report field additions that preserve backward compatibility.
- CI, agent-delivery, and code-review examples.
- Realistic but sanitized fixtures.

Before opening a pull request, make sure tests pass, no secrets or machine-local artifacts are committed, and any new behavior is documented in Chinese and English.

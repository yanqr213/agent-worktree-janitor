# CI Integration / CI 集成

## 中文

推荐把本工具放在发布前或 agent 交付前的 hygiene job 中。它不会删除文件，只会生成报告和退出码。

```yaml
name: workspace-hygiene

on:
  pull_request:
  push:
    branches: [main]

jobs:
  janitor:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: python -m pip install .
      - name: Capture git state
        run: |
          git status --porcelain > status.txt
          git worktree list --porcelain > worktrees.txt
      - name: Build cleanup plan
        run: |
          agent-worktree-janitor \
            --root . \
            --git-status-file status.txt \
            --worktree-file worktrees.txt \
            --out reports/janitor \
            --formats markdown,json,junit,scripts
      - uses: actions/upload-artifact@v4
        if: always()
        with:
          name: janitor-plan
          path: reports/janitor
```

常见策略：

- 日常开发：加 `--no-fail`，只上传报告。
- 发布前：使用默认 `fail_score=80`。
- 严格交付：把 `fail_score` 调低，并让 reviewer 检查 `janitor-plan.md`。
- 需要可执行下一步时：上传 `cleanup-plan.sh` 和 `cleanup-plan.ps1`，但保持命令注释，人工确认后再执行。

## English

Use the tool as a pre-release or agent-delivery hygiene gate. It only writes reports and returns an exit code; it does not delete files.

Recommended modes:

- Daily development: run with `--no-fail`.
- Release checks: use the default `fail_score=80`.
- Strict delivery: lower `fail_score` and review the Markdown artifact.
- Executable next steps: upload `cleanup-plan.sh` and `cleanup-plan.ps1`, keep commands commented, and execute only after review.

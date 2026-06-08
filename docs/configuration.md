# Configuration / 配置指南

## 中文

`agent-worktree-janitor` 使用一个 JSON 文件控制扫描规则。所有字段都是可选的；没有传 `--config` 时会使用内置默认值。

```json
{
  "ignore_patterns": [".git/**", "**/.git/**"],
  "keep_patterns": ["important/**", "README.md"],
  "cache_patterns": ["**/__pycache__/**", "**/.cache/**"],
  "build_patterns": ["**/dist/**", "**/build/**", "**/node_modules/**"],
  "report_patterns": ["**/reports/**", "**/*.log", "**/*.tmp"],
  "large_file_bytes": 5242880,
  "stale_days": 14,
  "fail_score": 80
}
```

字段说明：

- `ignore_patterns`：完全跳过的路径，常用于 `.git`、虚拟环境、私有数据目录。
- `keep_patterns`：即使命中其他规则也要保留的路径，适合 `README.md`、设计稿、手写示例。
- `cache_patterns`：可再生成缓存，默认建议 `delete`，低风险。
- `build_patterns`：构建产物或依赖目录，默认建议 `delete`，中风险。
- `report_patterns`：生成报告、日志、临时输出。新文件建议 `review`，超过 `stale_days` 建议 `delete`。
- `large_file_bytes`：未跟踪文件超过该大小会被标记为 `large-untracked`。
- `stale_days`：未跟踪文件或报告超过该天数会被视为过期。
- `fail_score`：计划风险分达到该值时 CLI 返回 1，适合 CI gate。

Glob 规则使用类 shell 匹配，路径统一按 `/` 处理。`**/reports/**` 可以同时匹配根目录和子目录中的 `reports`。

## English

`agent-worktree-janitor` reads an optional JSON configuration file. Missing fields use built-in defaults.

Key fields:

- `ignore_patterns`: paths skipped entirely.
- `keep_patterns`: paths recorded as kept even if another rule might match.
- `cache_patterns`: regenerable cache files.
- `build_patterns`: build outputs or dependency artifacts.
- `report_patterns`: generated reports, logs, and temporary outputs.
- `large_file_bytes`: threshold for large untracked files.
- `stale_days`: age threshold for stale reports and untracked files.
- `fail_score`: CI failure threshold for the final risk score.

Patterns are matched against normalized `/` paths. Use `--print-config` to inspect the effective configuration.

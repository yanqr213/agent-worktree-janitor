"""Plan assembly."""

from __future__ import annotations

from pathlib import Path
from typing import List

from .gitparse import parse_status_porcelain, parse_worktree_list
from .models import CleanupPlan, FileFinding, JanitorConfig, WorktreeFinding
from .scanner import scan_workspace


def build_cleanup_plan(
    root: str,
    config: JanitorConfig,
    status_text: str = "",
    worktree_text: str = "",
) -> CleanupPlan:
    root_path = Path(root)
    if not root_path.exists():
        raise ValueError(f"root does not exist: {root}")
    status_map = parse_status_porcelain(status_text or "")
    findings = scan_workspace(root_path, config, status_map)
    worktrees = classify_worktrees(parse_worktree_list(worktree_text or ""), root_path)
    total_size = sum(item.size_bytes for item in findings)
    warnings = build_warnings(findings, worktrees)
    risk_score = min(100, max([0] + [item.score for item in findings] + [item.score for item in worktrees]) + min(30, len(warnings) * 5))
    exit_code = 1 if risk_score >= config.fail_score else 0
    return CleanupPlan(str(root_path), total_size, findings, worktrees, warnings, risk_score, exit_code)


def classify_worktrees(entries, root_path: Path) -> List[WorktreeFinding]:
    result: List[WorktreeFinding] = []
    for entry in entries:
        state = entry.state
        if state == "prunable":
            result.append(WorktreeFinding(entry.path, entry.branch, entry.head, state, "prune", "medium", 50, "git reports worktree as prunable"))
        elif not Path(entry.path).exists():
            result.append(WorktreeFinding(entry.path, entry.branch, entry.head, "missing", "review", "medium", 45, "worktree path does not exist"))
        elif Path(entry.path).resolve() != root_path.resolve() and entry.branch.startswith("agent/"):
            result.append(WorktreeFinding(entry.path, entry.branch, entry.head, state, "review", "low", 20, "agent branch worktree may be temporary"))
    return result


def build_warnings(findings: List[FileFinding], worktrees: List[WorktreeFinding]) -> List[str]:
    warnings: List[str] = []
    if any(f.kind == "large-untracked" for f in findings):
        warnings.append("large untracked files require manual review")
    if any(f.action == "delete" and f.tracked_state in {"modified", "added"} for f in findings):
        warnings.append("delete candidates include changed tracked files")
    if any(w.action == "prune" for w in worktrees):
        warnings.append("git worktree output contains prunable entries")
    return warnings


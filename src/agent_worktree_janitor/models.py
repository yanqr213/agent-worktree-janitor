"""Data models."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class JanitorConfig:
    ignore_patterns: List[str] = field(default_factory=lambda: [".git/**", "**/.git/**"])
    keep_patterns: List[str] = field(default_factory=list)
    cache_patterns: List[str] = field(default_factory=lambda: ["**/__pycache__/**", "**/.pytest_cache/**", "**/.mypy_cache/**", "**/.ruff_cache/**"])
    build_patterns: List[str] = field(default_factory=lambda: ["**/dist/**", "**/build/**", "**/*.egg-info/**", "**/node_modules/**"])
    report_patterns: List[str] = field(default_factory=lambda: ["**/reports/**", "**/coverage/**", "**/*.log", "**/*.tmp"])
    large_file_bytes: int = 5 * 1024 * 1024
    stale_days: int = 14
    fail_score: int = 80

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ignore_patterns": self.ignore_patterns,
            "keep_patterns": self.keep_patterns,
            "cache_patterns": self.cache_patterns,
            "build_patterns": self.build_patterns,
            "report_patterns": self.report_patterns,
            "large_file_bytes": self.large_file_bytes,
            "stale_days": self.stale_days,
            "fail_score": self.fail_score,
        }


@dataclass
class FileFinding:
    path: str
    kind: str
    action: str
    risk: str
    score: int
    size_bytes: int
    age_days: float
    reason: str
    tracked_state: str = "unknown"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "path": self.path,
            "kind": self.kind,
            "action": self.action,
            "risk": self.risk,
            "score": self.score,
            "size_bytes": self.size_bytes,
            "age_days": round(self.age_days, 2),
            "reason": self.reason,
            "tracked_state": self.tracked_state,
        }


@dataclass
class WorktreeFinding:
    path: str
    branch: str
    head: str
    state: str
    action: str
    risk: str
    score: int
    reason: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "path": self.path,
            "branch": self.branch,
            "head": self.head,
            "state": self.state,
            "action": self.action,
            "risk": self.risk,
            "score": self.score,
            "reason": self.reason,
        }


@dataclass
class CleanupPlan:
    root: str
    total_size_bytes: int
    findings: List[FileFinding]
    worktrees: List[WorktreeFinding]
    warnings: List[str]
    risk_score: int
    exit_code: int

    def to_dict(self) -> Dict[str, Any]:
        return {
            "root": self.root,
            "summary": {
                "total_size_bytes": self.total_size_bytes,
                "file_findings": len(self.findings),
                "worktree_findings": len(self.worktrees),
                "warnings": len(self.warnings),
                "risk_score": self.risk_score,
                "exit_code": self.exit_code,
                "recommended_delete": sum(1 for finding in self.findings if finding.action == "delete"),
                "manual_review": sum(1 for finding in self.findings if finding.action == "review"),
            },
            "findings": [finding.to_dict() for finding in self.findings],
            "worktrees": [worktree.to_dict() for worktree in self.worktrees],
            "warnings": list(self.warnings),
        }


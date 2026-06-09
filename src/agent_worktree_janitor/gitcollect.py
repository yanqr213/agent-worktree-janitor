"""Read-only git collectors for local janitor scans."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import List


@dataclass(frozen=True)
class GitCollection:
    status_text: str = ""
    worktree_text: str = ""
    warnings: List[str] = field(default_factory=list)


def collect_git_context(root: str) -> GitCollection:
    """Collect git status and worktree text without mutating the repository."""

    root_path = Path(root)
    warnings: List[str] = []
    status_text = _run_git(root_path, ["status", "--porcelain"], warnings)
    worktree_text = _run_git(root_path, ["worktree", "list", "--porcelain"], warnings)
    return GitCollection(status_text=status_text, worktree_text=worktree_text, warnings=warnings)


def _run_git(root: Path, args: List[str], warnings: List[str]) -> str:
    command = ["git", "-C", str(root), *args]
    try:
        result = subprocess.run(
            command,
            check=False,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        warnings.append(f"git {' '.join(args)} failed: {exc}")
        return ""
    if result.returncode != 0:
        message = result.stderr.strip() or result.stdout.strip() or f"exit {result.returncode}"
        warnings.append(f"git {' '.join(args)} failed: {message}")
        return ""
    return result.stdout

"""Parsers for git status and git worktree text."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List


@dataclass
class GitStatusEntry:
    path: str
    status: str


@dataclass
class GitWorktreeEntry:
    path: str
    head: str = ""
    branch: str = ""
    state: str = "active"


def parse_status_porcelain(text: str) -> Dict[str, str]:
    result: Dict[str, str] = {}
    for raw in text.splitlines():
        if not raw.strip():
            continue
        status = raw[:2]
        path = raw[3:].strip() if len(raw) > 3 else ""
        if " -> " in path:
            path = path.split(" -> ", 1)[1]
        if path.startswith('"') and path.endswith('"'):
            path = path[1:-1]
        if path:
            result[path.replace("\\", "/")] = normalize_status(status)
    return result


def normalize_status(status: str) -> str:
    if status == "??":
        return "untracked"
    if "D" in status:
        return "deleted"
    if "A" in status:
        return "added"
    if "M" in status:
        return "modified"
    if "R" in status:
        return "renamed"
    return "changed"


def parse_worktree_list(text: str) -> List[GitWorktreeEntry]:
    entries: List[GitWorktreeEntry] = []
    current = None
    for line in text.splitlines():
        if not line.strip():
            if current:
                entries.append(current)
                current = None
            continue
        if line.startswith("worktree "):
            if current:
                entries.append(current)
            current = GitWorktreeEntry(path=line.split(" ", 1)[1].strip())
        elif current and line.startswith("HEAD "):
            current.head = line.split(" ", 1)[1].strip()
        elif current and line.startswith("branch "):
            current.branch = line.split(" ", 1)[1].strip().replace("refs/heads/", "")
        elif current:
            marker = line.strip()
            if marker.startswith("prunable"):
                current.state = "prunable"
            elif marker in {"bare", "detached"}:
                current.state = marker
    if current:
        entries.append(current)
    return entries

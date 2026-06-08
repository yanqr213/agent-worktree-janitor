"""Workspace scanner."""

from __future__ import annotations

import fnmatch
import os
import time
from pathlib import Path
from typing import Dict, Iterable, Iterator, List

from .models import FileFinding, JanitorConfig


def iter_files(root: Path, config: JanitorConfig) -> Iterator[Path]:
    for dirpath, dirnames, filenames in os.walk(root):
        current = Path(dirpath)
        rel_dir = relpath(current, root)
        dirnames[:] = [
            name
            for name in dirnames
            if not should_ignore(join_rel(rel_dir, name) + "/", config.ignore_patterns)
        ]
        for filename in filenames:
            path = current / filename
            rel = relpath(path, root)
            if should_ignore(rel, config.ignore_patterns):
                continue
            yield path


def scan_workspace(root: Path, config: JanitorConfig, status_map: Dict[str, str] = None, now: float = None) -> List[FileFinding]:
    now = time.time() if now is None else now
    status_map = status_map or {}
    findings: List[FileFinding] = []
    for path in iter_files(root, config):
        rel = relpath(path, root)
        stat = path.stat()
        age_days = max(0.0, (now - stat.st_mtime) / 86400.0)
        state = status_map.get(rel, "unknown")
        finding = classify_file(rel, stat.st_size, age_days, state, config)
        if finding:
            findings.append(finding)
    return sorted(findings, key=lambda item: (-item.score, item.path))


def classify_file(rel: str, size: int, age_days: float, state: str, config: JanitorConfig) -> FileFinding:
    if should_ignore(rel, config.keep_patterns):
        return FileFinding(rel, "kept", "keep", "low", 0, size, age_days, "matches keep pattern", state)
    if should_ignore(rel, config.cache_patterns):
        return FileFinding(rel, "cache", "delete", "low", 15, size, age_days, "cache file can usually be regenerated", state)
    if should_ignore(rel, config.build_patterns):
        return FileFinding(rel, "build", "delete", "medium", 35, size, age_days, "build or dependency artifact should not be committed", state)
    if should_ignore(rel, config.report_patterns):
        score = 20 if age_days >= config.stale_days else 10
        return FileFinding(rel, "report", "delete" if age_days >= config.stale_days else "review", "low", score, size, age_days, "generated report or temporary output", state)
    if size >= config.large_file_bytes and state == "untracked":
        return FileFinding(rel, "large-untracked", "review", "high", 70, size, age_days, "large untracked file needs manual review", state)
    if state == "untracked" and age_days >= config.stale_days:
        return FileFinding(rel, "stale-untracked", "review", "medium", 45, size, age_days, "stale untracked file may be abandoned agent output", state)
    return None


def should_ignore(rel: str, patterns: Iterable[str]) -> bool:
    normalized = rel.replace("\\", "/")
    for pattern in patterns:
        pat = pattern.replace("\\", "/")
        if fnmatch.fnmatch(normalized, pat):
            return True
        if pat.startswith("**/") and fnmatch.fnmatch(normalized, pat[3:]):
            return True
        if pat.endswith("/**") and normalized.startswith(pat[:-3]):
            return True
    return False


def relpath(path: Path, root: Path) -> str:
    if path == root:
        return "."
    return path.relative_to(root).as_posix()


def join_rel(parent: str, name: str) -> str:
    return name if parent == "." else f"{parent}/{name}"


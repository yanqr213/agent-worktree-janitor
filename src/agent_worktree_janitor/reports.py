"""Report rendering."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Iterable

from .models import CleanupPlan


def write_reports(plan: CleanupPlan, out_dir: Path, formats: Iterable[str]) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    requested = set(formats)
    if "all" in requested:
        requested = {"json", "markdown", "junit"}
    outputs = {}
    if "json" in requested:
        path = out_dir / "janitor-plan.json"
        write_json(path, plan.to_dict())
        outputs["json"] = str(path)
    if "markdown" in requested or "md" in requested:
        path = out_dir / "janitor-plan.md"
        write_text(path, render_markdown(plan))
        outputs["markdown"] = str(path)
    if "junit" in requested:
        path = out_dir / "junit.xml"
        write_text(path, render_junit(plan))
        outputs["junit"] = str(path)
    return outputs


def render_markdown(plan: CleanupPlan) -> str:
    lines = [
        "# Agent Worktree Janitor Plan",
        "",
        f"- Root: `{plan.root}`",
        f"- Risk score: **{plan.risk_score}/100**",
        f"- File findings: {len(plan.findings)}",
        f"- Worktree findings: {len(plan.worktrees)}",
        f"- Total candidate size: {plan.total_size_bytes} bytes",
        "",
        "## File Findings",
        "",
        "| Action | Risk | Score | Kind | Path | Reason |",
        "| --- | --- | ---: | --- | --- | --- |",
    ]
    if not plan.findings:
        lines.append("| keep | low | 0 | none | `.` | No cleanup candidates. |")
    for finding in plan.findings:
        lines.append(f"| {finding.action} | {finding.risk} | {finding.score} | {finding.kind} | `{finding.path}` | {escape_pipe(finding.reason)} |")
    lines.extend(["", "## Worktree Findings", "", "| Action | Risk | Score | Branch | Path | Reason |", "| --- | --- | ---: | --- | --- | --- |"])
    if not plan.worktrees:
        lines.append("| keep | low | 0 | - | `.` | No worktree findings. |")
    for worktree in plan.worktrees:
        lines.append(f"| {worktree.action} | {worktree.risk} | {worktree.score} | `{worktree.branch}` | `{worktree.path}` | {escape_pipe(worktree.reason)} |")
    if plan.warnings:
        lines.extend(["", "## Warnings", ""])
        for warning in plan.warnings:
            lines.append(f"- {warning}")
    lines.append("")
    return "\n".join(lines)


def render_junit(plan: CleanupPlan) -> str:
    failures = [item for item in plan.findings if item.risk == "high"] + [item for item in plan.worktrees if item.risk == "high"]
    tests = max(1, len(plan.findings) + len(plan.worktrees))
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<testsuite name="agent-worktree-janitor" tests="{tests}" failures="{len(failures)}">',
    ]
    if not plan.findings and not plan.worktrees:
        lines.append('  <testcase classname="agent_worktree_janitor" name="workspace_clean" />')
    for finding in plan.findings:
        lines.append(f'  <testcase classname="agent_worktree_janitor.file" name="{html.escape(finding.path)}">')
        if finding.risk == "high":
            lines.append(f'    <failure message="{html.escape(finding.reason)}" type="{finding.risk}">{html.escape(finding.reason)}</failure>')
        lines.append("  </testcase>")
    for worktree in plan.worktrees:
        lines.append(f'  <testcase classname="agent_worktree_janitor.worktree" name="{html.escape(worktree.path)}">')
        if worktree.risk == "high":
            lines.append(f'    <failure message="{html.escape(worktree.reason)}" type="{worktree.risk}">{html.escape(worktree.reason)}</failure>')
        lines.append("  </testcase>")
    lines.append("</testsuite>")
    return "\n".join(lines) + "\n"


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False, sort_keys=True)
        handle.write("\n")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def escape_pipe(value: str) -> str:
    return str(value).replace("|", "\\|")


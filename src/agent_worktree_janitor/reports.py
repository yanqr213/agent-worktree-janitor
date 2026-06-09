"""Report rendering."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Iterable

from .models import CleanupPlan, FileFinding


TRACKED_DELETE_STATES = {"added", "deleted", "modified", "renamed"}


def write_reports(plan: CleanupPlan, out_dir: Path, formats: Iterable[str]) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    requested = set(formats)
    if "all" in requested:
        requested = {"json", "markdown", "junit", "summary", "bash", "powershell"}
    if "scripts" in requested:
        requested.update({"bash", "powershell"})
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
    if "summary" in requested or "brief" in requested or "pr" in requested:
        path = out_dir / "janitor-summary.md"
        write_text(path, render_summary(plan))
        outputs["summary"] = str(path)
    if "bash" in requested or "sh" in requested:
        path = out_dir / "cleanup-plan.sh"
        write_text(path, render_bash_plan(plan))
        outputs["bash"] = str(path)
    if "powershell" in requested or "ps1" in requested:
        path = out_dir / "cleanup-plan.ps1"
        write_text(path, render_powershell_plan(plan))
        outputs["powershell"] = str(path)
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


def render_summary(plan: CleanupPlan) -> str:
    delete_candidates = [finding for finding in plan.findings if finding.action == "delete"]
    review_candidates = [finding for finding in plan.findings if finding.action == "review"]
    prune_candidates = [worktree for worktree in plan.worktrees if worktree.action == "prune"]
    status = "BLOCKED" if plan.risk_score >= 80 else "REVIEW" if plan.findings or plan.worktrees else "CLEAN"
    lines = [
        "# Agent Workspace Cleanup Summary",
        "",
        f"**Status:** {status}",
        "",
        "## Snapshot",
        "",
        f"- Root: `{plan.root}`",
        f"- Risk score: {plan.risk_score}/100",
        f"- File findings: {len(plan.findings)}",
        f"- Worktree findings: {len(plan.worktrees)}",
        f"- Delete candidates: {len(delete_candidates)}",
        f"- Manual review candidates: {len(review_candidates)}",
        f"- Worktree prune candidates: {len(prune_candidates)}",
        f"- Candidate size: {plan.total_size_bytes} bytes",
        "",
        "## Review Checklist",
        "",
        "- [ ] Confirm tracked changes are intentional before deleting any generated artifact.",
        "- [ ] Review large or stale untracked files before preserving or deleting them.",
        "- [ ] Run generated cleanup scripts only after uncommenting accepted commands by hand.",
        "- [ ] Run `git worktree prune --dry-run` before any real worktree prune.",
        "",
        "## Top File Findings",
        "",
        "| Action | Risk | Score | Kind | Path | Reason |",
        "| --- | --- | ---: | --- | --- | --- |",
    ]
    for finding in plan.findings[:10]:
        lines.append(
            f"| {finding.action} | {finding.risk} | {finding.score} | {finding.kind} | "
            f"`{escape_pipe(finding.path)}` | {escape_pipe(finding.reason)} |"
        )
    if not plan.findings:
        lines.append("| keep | low | 0 | none | `.` | No cleanup candidates. |")
    lines.extend(["", "## Worktree Findings", "", "| Action | Risk | Score | Branch | Path | Reason |", "| --- | --- | ---: | --- | --- | --- |"])
    for worktree in plan.worktrees[:10]:
        lines.append(
            f"| {worktree.action} | {worktree.risk} | {worktree.score} | "
            f"`{escape_pipe(worktree.branch or '-')}` | `{escape_pipe(worktree.path)}` | {escape_pipe(worktree.reason)} |"
        )
    if not plan.worktrees:
        lines.append("| keep | low | 0 | - | `.` | No worktree findings. |")
    if plan.warnings:
        lines.extend(["", "## Warnings", ""])
        for warning in plan.warnings[:10]:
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


def render_bash_plan(plan: CleanupPlan) -> str:
    lines = [
        "#!/usr/bin/env bash",
        "set -euo pipefail",
        "",
        "# Agent Worktree Janitor cleanup command plan",
        "# This file is generated as a review artifact. Destructive commands stay commented out.",
        "# Review each line, then remove the leading '# ' only for actions you explicitly accept.",
        f"# Risk score: {plan.risk_score}/100",
        f"# File findings: {len(plan.findings)}",
        f"# Worktree findings: {len(plan.worktrees)}",
        "",
        f"cd -- {shell_quote(bash_path(plan.root))}",
        "",
        "# File cleanup candidates",
    ]
    emitted = 0
    for finding in plan.findings:
        if finding.action != "delete":
            continue
        lines.extend(render_bash_file_candidate(finding))
        emitted += 1
    if not emitted:
        lines.append("# No file delete candidates.")
    lines.extend(["", "# Worktree cleanup candidates"])
    prune_candidates = [worktree for worktree in plan.worktrees if worktree.action == "prune"]
    if prune_candidates:
        for worktree in prune_candidates:
            lines.append(render_worktree_comment(worktree))
        lines.append("git worktree prune --dry-run")
        lines.append("# git worktree prune")
    else:
        lines.append("# No git worktree prune candidates.")
    lines.append("")
    return "\n".join(lines)


def render_powershell_plan(plan: CleanupPlan) -> str:
    lines = [
        "$ErrorActionPreference = 'Stop'",
        "",
        "# Agent Worktree Janitor cleanup command plan",
        "# This file is generated as a review artifact. Destructive commands stay commented out.",
        "# Review each line, then remove the leading '# ' only for actions you explicitly accept.",
        f"# Risk score: {plan.risk_score}/100",
        f"# File findings: {len(plan.findings)}",
        f"# Worktree findings: {len(plan.worktrees)}",
        "",
        f"Set-Location -LiteralPath {powershell_quote(plan.root)}",
        "",
        "# File cleanup candidates",
    ]
    emitted = 0
    for finding in plan.findings:
        if finding.action != "delete":
            continue
        lines.extend(render_powershell_file_candidate(finding))
        emitted += 1
    if not emitted:
        lines.append("# No file delete candidates.")
    lines.extend(["", "# Worktree cleanup candidates"])
    prune_candidates = [worktree for worktree in plan.worktrees if worktree.action == "prune"]
    if prune_candidates:
        for worktree in prune_candidates:
            lines.append(render_worktree_comment(worktree))
        lines.append("git worktree prune --dry-run")
        lines.append("# git worktree prune")
    else:
        lines.append("# No git worktree prune candidates.")
    lines.append("")
    return "\n".join(lines)


def render_bash_file_candidate(finding: FileFinding) -> list:
    lines = [
        f"# delete {safe_comment(finding.risk)} score={finding.score} kind={safe_comment(finding.kind)} tracked={safe_comment(finding.tracked_state)} path={safe_comment(finding.path)}",
    ]
    if finding.tracked_state in TRACKED_DELETE_STATES:
        lines.append("# skipped: tracked changes must be resolved manually before cleanup")
    elif has_line_break(finding.path):
        lines.append("# skipped: path contains a line break and must be handled manually")
    else:
        lines.append(f"# rm -f -- {shell_quote(finding.path)}")
    return lines


def render_powershell_file_candidate(finding: FileFinding) -> list:
    lines = [
        f"# delete {safe_comment(finding.risk)} score={finding.score} kind={safe_comment(finding.kind)} tracked={safe_comment(finding.tracked_state)} path={safe_comment(finding.path)}",
    ]
    if finding.tracked_state in TRACKED_DELETE_STATES:
        lines.append("# skipped: tracked changes must be resolved manually before cleanup")
    elif has_line_break(finding.path):
        lines.append("# skipped: path contains a line break and must be handled manually")
    else:
        lines.append(f"# Remove-Item -LiteralPath {powershell_quote(finding.path)} -Force")
    return lines


def render_worktree_comment(worktree) -> str:
    return (
        f"# prune {safe_comment(worktree.risk)} score={worktree.score} "
        f"branch={safe_comment(worktree.branch or '-')} path={safe_comment(worktree.path)}"
    )


def safe_comment(value: str) -> str:
    return str(value).replace("\r", "\\r").replace("\n", "\\n")


def has_line_break(value: str) -> bool:
    text = str(value)
    return "\n" in text or "\r" in text


def shell_quote(value: str) -> str:
    return "'" + str(value).replace("'", "'\"'\"'") + "'"


def bash_path(value: str) -> str:
    return str(value).replace("\\", "/")


def powershell_quote(value: str) -> str:
    return "'" + str(value).replace("'", "''") + "'"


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

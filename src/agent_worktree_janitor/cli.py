"""Command-line interface."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import List

from . import __version__
from .config import explain_config, load_config
from .gitcollect import collect_git_context
from .planner import build_cleanup_plan
from .reports import write_reports


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="agent-worktree-janitor", description="Build safe cleanup plans for AI-agent workspaces.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--root", default=".", help="workspace root to scan")
    parser.add_argument("--config", help="JSON config path")
    parser.add_argument("--git-status-file", help="file containing git status --porcelain output")
    parser.add_argument("--worktree-file", help="file containing git worktree list --porcelain output")
    parser.add_argument("--collect-git", action="store_true", help="collect git status and worktree data from --root using read-only git commands")
    parser.add_argument("--out", default="reports", help="report output directory")
    parser.add_argument("--formats", default="markdown,json,junit", help="comma-separated formats: markdown,json,junit,summary,bash,powershell,scripts,all")
    parser.add_argument("--no-fail", action="store_true", help="always exit 0 after writing reports")
    parser.add_argument("--print-config", action="store_true", help="print effective config and exit")
    return parser


def main(argv: List[str] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        config = load_config(args.config)
        if args.print_config:
            print(explain_config(config))
            return 0
        status_text = Path(args.git_status_file).read_text(encoding="utf-8") if args.git_status_file else ""
        worktree_text = Path(args.worktree_file).read_text(encoding="utf-8") if args.worktree_file else ""
        collect_warnings = []
        if args.collect_git:
            collection = collect_git_context(args.root)
            if not args.git_status_file:
                status_text = collection.status_text
            if not args.worktree_file:
                worktree_text = collection.worktree_text
            collect_warnings = collection.warnings
        plan = build_cleanup_plan(args.root, config, status_text, worktree_text)
        plan.warnings.extend(collect_warnings)
        write_reports(plan, Path(args.out), parse_formats(args.formats))
        print(
            f"Agent Worktree Janitor: {len(plan.findings)} file findings, "
            f"{len(plan.worktrees)} worktree findings, risk {plan.risk_score}/100. Reports: {args.out}"
        )
        return 0 if args.no_fail else plan.exit_code
    except (OSError, ValueError) as exc:
        print(f"agent-worktree-janitor: {exc}")
        return 2


def parse_formats(value: str) -> List[str]:
    result = [item.strip().lower() for item in value.split(",") if item.strip()]
    allowed = {"markdown", "md", "json", "junit", "summary", "brief", "pr", "bash", "sh", "powershell", "ps1", "scripts", "all"}
    unknown = [item for item in result if item not in allowed]
    if unknown:
        raise ValueError(f"unknown report format(s): {', '.join(unknown)}")
    return result or ["markdown", "json", "junit"]

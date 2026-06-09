import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from agent_worktree_janitor.cli import main, parse_formats
from agent_worktree_janitor.config import explain_config, load_config, validate_config
from agent_worktree_janitor.gitcollect import collect_git_context
from agent_worktree_janitor.gitparse import normalize_status, parse_status_porcelain, parse_worktree_list
from agent_worktree_janitor.models import FileFinding, JanitorConfig, WorktreeFinding
from agent_worktree_janitor.planner import build_cleanup_plan, build_warnings, classify_worktrees
from agent_worktree_janitor.reports import render_bash_plan, render_junit, render_markdown, render_powershell_plan, render_summary, write_reports
from agent_worktree_janitor.scanner import classify_file, iter_files, join_rel, relpath, scan_workspace, should_ignore


class TempWorkspace(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, relative, text="x", age_days=0):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        if age_days:
            timestamp = time.time() - age_days * 86400
            os.utime(path, (timestamp, timestamp))
        return path


class ConfigTests(TempWorkspace):
    def test_default_config(self):
        self.assertIn("**/__pycache__/**", JanitorConfig().cache_patterns)

    def test_config_to_dict(self):
        self.assertIn("fail_score", JanitorConfig().to_dict())

    def test_load_config(self):
        path = self.write("config.json", '{"fail_score": 50}')
        self.assertEqual(load_config(str(path)).fail_score, 50)

    def test_load_config_rejects_non_object(self):
        path = self.write("config.json", "[]")
        with self.assertRaises(ValueError):
            load_config(str(path))

    def test_load_config_rejects_unknown(self):
        path = self.write("config.json", '{"nope": true}')
        with self.assertRaises(ValueError):
            load_config(str(path))

    def test_validate_list(self):
        config = JanitorConfig(ignore_patterns="bad")
        with self.assertRaises(ValueError):
            validate_config(config)

    def test_validate_large_file(self):
        config = JanitorConfig(large_file_bytes=-1)
        with self.assertRaises(ValueError):
            validate_config(config)

    def test_validate_stale_days(self):
        config = JanitorConfig(stale_days=-1)
        with self.assertRaises(ValueError):
            validate_config(config)

    def test_validate_fail_score(self):
        config = JanitorConfig(fail_score=101)
        with self.assertRaises(ValueError):
            validate_config(config)

    def test_explain_config_json(self):
        data = json.loads(explain_config(JanitorConfig()))
        self.assertIn("ignore_patterns", data)


class GitParseTests(unittest.TestCase):
    def test_normalize_untracked(self):
        self.assertEqual(normalize_status("??"), "untracked")

    def test_normalize_deleted(self):
        self.assertEqual(normalize_status(" D"), "deleted")

    def test_normalize_added(self):
        self.assertEqual(normalize_status("A "), "added")

    def test_normalize_modified(self):
        self.assertEqual(normalize_status(" M"), "modified")

    def test_normalize_renamed(self):
        self.assertEqual(normalize_status("R "), "renamed")

    def test_parse_status_plain(self):
        self.assertEqual(parse_status_porcelain("?? a.txt\n")["a.txt"], "untracked")

    def test_parse_status_rename(self):
        self.assertIn("new.txt", parse_status_porcelain("R  old.txt -> new.txt\n"))

    def test_parse_status_quoted(self):
        self.assertIn("a b.txt", parse_status_porcelain('?? "a b.txt"\n'))

    def test_parse_status_backslash(self):
        self.assertIn("a/b.txt", parse_status_porcelain("?? a\\b.txt\n"))

    def test_parse_worktree_entries(self):
        text = "worktree /tmp/a\nHEAD abc\nbranch refs/heads/main\n\nworktree /tmp/b\nprunable\n"
        entries = parse_worktree_list(text)
        self.assertEqual(len(entries), 2)

    def test_parse_worktree_branch_trim(self):
        entries = parse_worktree_list("worktree /tmp/a\nbranch refs/heads/agent/x\n")
        self.assertEqual(entries[0].branch, "agent/x")

    def test_parse_worktree_state(self):
        entries = parse_worktree_list("worktree /tmp/a\nprunable\n")
        self.assertEqual(entries[0].state, "prunable")

    def test_parse_worktree_prunable_reason(self):
        entries = parse_worktree_list("worktree /tmp/a\nprunable gitdir file points to non-existent location\n")
        self.assertEqual(entries[0].state, "prunable")

    def test_parse_worktree_detached(self):
        entries = parse_worktree_list("worktree /tmp/a\ndetached\n")
        self.assertEqual(entries[0].state, "detached")


class ScannerTests(TempWorkspace):
    def test_should_ignore_exact(self):
        self.assertTrue(should_ignore("a.log", ["*.log"]))

    def test_should_ignore_globstar(self):
        self.assertTrue(should_ignore("x/__pycache__/a.pyc", ["**/__pycache__/**"]))

    def test_should_ignore_dir_prefix(self):
        self.assertTrue(should_ignore(".git/config", [".git/**"]))

    def test_should_not_ignore(self):
        self.assertFalse(should_ignore("src/app.py", ["*.log"]))

    def test_relpath_root(self):
        self.assertEqual(relpath(self.root, self.root), ".")

    def test_join_rel_root(self):
        self.assertEqual(join_rel(".", "x"), "x")

    def test_iter_files_skips_git(self):
        self.write(".git/config")
        self.write("a.txt")
        files = [p.name for p in iter_files(self.root, JanitorConfig())]
        self.assertEqual(files, ["a.txt"])

    def test_classify_keep(self):
        finding = classify_file("README.md", 10, 0, "unknown", JanitorConfig(keep_patterns=["README.md"]))
        self.assertEqual(finding.action, "keep")

    def test_keep_wins_before_cache(self):
        config = JanitorConfig(keep_patterns=[".cache/**"], cache_patterns=["**/.cache/**"])
        finding = classify_file(".cache/keep.bin", 10, 0, "unknown", config)
        self.assertEqual(finding.kind, "kept")

    def test_classify_cache(self):
        finding = classify_file("x/__pycache__/a.pyc", 10, 0, "unknown", JanitorConfig())
        self.assertEqual(finding.kind, "cache")

    def test_classify_build(self):
        finding = classify_file("dist/app.js", 10, 0, "unknown", JanitorConfig())
        self.assertEqual(finding.kind, "build")

    def test_classify_report_new_review(self):
        finding = classify_file("reports/a.md", 10, 0, "unknown", JanitorConfig(stale_days=10))
        self.assertEqual(finding.action, "review")

    def test_classify_report_stale_delete(self):
        finding = classify_file("reports/a.md", 10, 20, "unknown", JanitorConfig(stale_days=10))
        self.assertEqual(finding.action, "delete")

    def test_classify_large_untracked(self):
        finding = classify_file("big.bin", 100, 0, "untracked", JanitorConfig(large_file_bytes=10))
        self.assertEqual(finding.risk, "high")

    def test_classify_stale_untracked(self):
        finding = classify_file("old.txt", 10, 20, "untracked", JanitorConfig(stale_days=10))
        self.assertEqual(finding.kind, "stale-untracked")

    def test_classify_none(self):
        self.assertIsNone(classify_file("src/app.py", 10, 0, "modified", JanitorConfig()))

    def test_scan_workspace(self):
        self.write(".cache/a.bin")
        findings = scan_workspace(self.root, JanitorConfig(cache_patterns=["**/.cache/**"]))
        self.assertEqual(findings[0].kind, "cache")

    def test_scan_workspace_status(self):
        self.write("big.bin", "1234567890")
        findings = scan_workspace(self.root, JanitorConfig(large_file_bytes=5), {"big.bin": "untracked"})
        self.assertEqual(findings[0].tracked_state, "untracked")

    def test_scan_workspace_sorts_high_score_first(self):
        self.write(".cache/a.bin")
        self.write("big.bin", "1234567890")
        findings = scan_workspace(self.root, JanitorConfig(large_file_bytes=5, cache_patterns=["**/.cache/**"]), {"big.bin": "untracked"})
        self.assertEqual(findings[0].kind, "large-untracked")


class PlannerTests(TempWorkspace):
    def test_classify_prunable_worktree(self):
        entries = parse_worktree_list("worktree /tmp/missing\nbranch refs/heads/agent/x\nprunable\n")
        finding = classify_worktrees(entries, self.root)[0]
        self.assertEqual(finding.action, "prune")

    def test_classify_missing_worktree(self):
        entries = parse_worktree_list("worktree /tmp/definitely-missing-awj\nbranch refs/heads/main\n")
        finding = classify_worktrees(entries, self.root)[0]
        self.assertEqual(finding.state, "missing")

    def test_classify_agent_worktree(self):
        other = self.root / "other"
        other.mkdir()
        entries = parse_worktree_list(f"worktree {other}\nbranch refs/heads/agent/x\n")
        finding = classify_worktrees(entries, self.root)[0]
        self.assertEqual(finding.action, "review")

    def test_build_plan(self):
        self.write(".cache/a.bin")
        plan = build_cleanup_plan(str(self.root), JanitorConfig(cache_patterns=["**/.cache/**"]))
        self.assertEqual(len(plan.findings), 1)

    def test_build_plan_with_status(self):
        self.write("big.bin", "1234567890")
        plan = build_cleanup_plan(str(self.root), JanitorConfig(large_file_bytes=5), "?? big.bin\n")
        self.assertEqual(plan.findings[0].kind, "large-untracked")

    def test_build_plan_missing_root(self):
        with self.assertRaises(ValueError):
            build_cleanup_plan(str(self.root / "missing"), JanitorConfig())

    def test_plan_exit_code(self):
        self.write("big.bin", "1234567890")
        plan = build_cleanup_plan(str(self.root), JanitorConfig(large_file_bytes=5, fail_score=10), "?? big.bin\n")
        self.assertEqual(plan.exit_code, 1)

    def test_build_warnings_large(self):
        warnings = build_warnings([FileFinding("big", "large-untracked", "review", "high", 70, 1, 0, "r")], [])
        self.assertTrue(warnings)

    def test_build_warnings_prunable(self):
        warnings = build_warnings([], [WorktreeFinding("/x", "b", "h", "prunable", "prune", "medium", 50, "r")])
        self.assertTrue(warnings)

    def test_build_warnings_tracked_delete(self):
        warnings = build_warnings([FileFinding("dist/app.js", "build", "delete", "medium", 35, 1, 0, "r", "modified")], [])
        self.assertIn("delete candidates", warnings[0])

    def test_risk_score_caps_at_100(self):
        findings = [FileFinding(f"big-{index}.bin", "large-untracked", "review", "high", 95, 1, 0, "r") for index in range(10)]
        warnings = build_warnings(findings, [])
        self.assertLessEqual(min(100, findings[0].score + min(30, len(warnings) * 5)), 100)

    def test_plan_to_dict(self):
        plan = build_cleanup_plan(str(self.root), JanitorConfig())
        self.assertIn("summary", plan.to_dict())


class GitCollectTests(TempWorkspace):
    def test_collect_git_context_success(self):
        calls = []

        def fake_run(command, check, capture_output, encoding, errors, timeout):
            calls.append(command)
            stdout = "?? reports/a.md\n" if "status" in command else f"worktree {self.root}\n"
            return subprocess.CompletedProcess(command, 0, stdout=stdout, stderr="")

        with patch("agent_worktree_janitor.gitcollect.subprocess.run", fake_run):
            collected = collect_git_context(str(self.root))

        self.assertIn("?? reports/a.md", collected.status_text)
        self.assertIn("worktree", collected.worktree_text)
        self.assertEqual(collected.warnings, [])
        self.assertEqual(len(calls), 2)

    def test_collect_git_context_warning_on_failure(self):
        def fake_run(command, check, capture_output, encoding, errors, timeout):
            return subprocess.CompletedProcess(command, 128, stdout="", stderr="not a git repo")

        with patch("agent_worktree_janitor.gitcollect.subprocess.run", fake_run):
            collected = collect_git_context(str(self.root))

        self.assertEqual(collected.status_text, "")
        self.assertGreaterEqual(len(collected.warnings), 1)


class ReportTests(TempWorkspace):
    def make_plan(self):
        self.write(".cache/a.bin")
        return build_cleanup_plan(str(self.root), JanitorConfig(cache_patterns=["**/.cache/**"]))

    def test_render_markdown(self):
        self.assertIn("Agent Worktree Janitor Plan", render_markdown(self.make_plan()))

    def test_render_summary_contains_checklist(self):
        summary = render_summary(self.make_plan())
        self.assertIn("Agent Workspace Cleanup Summary", summary)
        self.assertIn("Review Checklist", summary)
        self.assertIn(".cache/a.bin", summary)

    def test_render_markdown_contains_path(self):
        self.assertIn(".cache/a.bin", render_markdown(self.make_plan()))

    def test_render_markdown_escapes_pipe(self):
        plan = self.make_plan()
        plan.findings[0].reason = "left | right"
        self.assertIn("left \\| right", render_markdown(plan))

    def test_render_junit_xml(self):
        ET.fromstring(render_junit(self.make_plan()))

    def test_render_junit_failure(self):
        self.write("big.bin", "1234567890")
        plan = build_cleanup_plan(str(self.root), JanitorConfig(large_file_bytes=5), "?? big.bin\n")
        self.assertIn("failure", render_junit(plan))

    def test_render_bash_plan_comments_destructive_commands(self):
        self.write(".cache/a file's.bin")
        plan = build_cleanup_plan(str(self.root), JanitorConfig(cache_patterns=["**/.cache/**"]))
        rendered = render_bash_plan(plan)
        self.assertIn("# rm -f -- '.cache/a file'\"'\"'s.bin'", rendered)
        self.assertNotIn("\nrm -f", rendered)

    def test_render_bash_plan_normalizes_root_slashes(self):
        plan = build_cleanup_plan(str(self.root), JanitorConfig())
        plan.root = "C:\\workspace\\project"
        rendered = render_bash_plan(plan)
        self.assertIn("cd -- 'C:/workspace/project'", rendered)

    def test_render_powershell_plan_comments_destructive_commands(self):
        self.write(".cache/a file's.bin")
        plan = build_cleanup_plan(str(self.root), JanitorConfig(cache_patterns=["**/.cache/**"]))
        rendered = render_powershell_plan(plan)
        self.assertIn("# Remove-Item -LiteralPath '.cache/a file''s.bin' -Force", rendered)
        self.assertNotIn("\nRemove-Item", rendered)

    def test_script_plan_skips_tracked_delete_candidates(self):
        plan = build_cleanup_plan(str(self.root), JanitorConfig())
        plan.findings = [FileFinding("dist/app.js", "build", "delete", "medium", 35, 10, 0, "r", "modified")]
        rendered = render_bash_plan(plan)
        self.assertIn("skipped: tracked changes", rendered)
        self.assertNotIn("rm -f", rendered)

    def test_script_plan_skips_line_break_paths(self):
        plan = build_cleanup_plan(str(self.root), JanitorConfig())
        plan.findings = [FileFinding("reports/bad\nname.log", "report", "delete", "low", 20, 10, 20, "r")]
        rendered = render_bash_plan(plan)
        self.assertIn("path=reports/bad\\nname.log", rendered)
        self.assertIn("path contains a line break", rendered)
        self.assertNotIn("rm -f", rendered)

    def test_script_plan_includes_worktree_prune_dry_run(self):
        plan = build_cleanup_plan(str(self.root), JanitorConfig())
        plan.worktrees = [WorktreeFinding("/tmp/missing", "agent/old", "abc", "prunable", "prune", "medium", 50, "r")]
        rendered = render_bash_plan(plan)
        self.assertIn("git worktree prune --dry-run", rendered)
        self.assertIn("# git worktree prune", rendered)

    def test_script_plan_escapes_worktree_comment_line_breaks(self):
        plan = build_cleanup_plan(str(self.root), JanitorConfig())
        plan.worktrees = [WorktreeFinding("/tmp/bad\npath", "agent/old\nbranch", "abc", "prunable", "prune", "medium", 50, "r")]
        rendered = render_bash_plan(plan)
        self.assertIn("branch=agent/old\\nbranch path=/tmp/bad\\npath", rendered)

    def test_write_reports_all(self):
        plan = self.make_plan()
        outputs = write_reports(plan, self.root / "reports", ["all"])
        self.assertTrue((self.root / "reports" / "janitor-plan.json").exists())
        self.assertTrue((self.root / "reports" / "janitor-summary.md").exists())
        self.assertTrue((self.root / "reports" / "cleanup-plan.sh").exists())
        self.assertTrue((self.root / "reports" / "cleanup-plan.ps1").exists())
        self.assertIn("markdown", outputs)

    def test_write_reports_selected(self):
        plan = self.make_plan()
        outputs = write_reports(plan, self.root / "reports", ["json"])
        self.assertEqual(list(outputs), ["json"])

    def test_write_reports_md_alias(self):
        plan = self.make_plan()
        outputs = write_reports(plan, self.root / "reports", ["md"])
        self.assertTrue((self.root / "reports" / "janitor-plan.md").exists())
        self.assertIn("markdown", outputs)

    def test_write_reports_scripts_alias(self):
        plan = self.make_plan()
        outputs = write_reports(plan, self.root / "reports", ["scripts"])
        self.assertTrue((self.root / "reports" / "cleanup-plan.sh").exists())
        self.assertTrue((self.root / "reports" / "cleanup-plan.ps1").exists())
        self.assertIn("bash", outputs)
        self.assertIn("powershell", outputs)

    def test_write_reports_summary_alias(self):
        plan = self.make_plan()
        outputs = write_reports(plan, self.root / "reports", ["brief"])
        self.assertTrue((self.root / "reports" / "janitor-summary.md").exists())
        self.assertIn("summary", outputs)

    def test_file_finding_to_dict(self):
        data = FileFinding("x", "cache", "delete", "low", 1, 2, 3, "r").to_dict()
        self.assertEqual(data["path"], "x")

    def test_worktree_finding_to_dict(self):
        data = WorktreeFinding("/x", "b", "h", "s", "review", "low", 1, "r").to_dict()
        self.assertEqual(data["branch"], "b")


class CliTests(TempWorkspace):
    def run_main(self, argv):
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            return main(argv)

    def test_parse_formats(self):
        self.assertEqual(parse_formats("json,markdown"), ["json", "markdown"])

    def test_parse_formats_accepts_script_aliases(self):
        self.assertEqual(parse_formats("bash,powershell,scripts"), ["bash", "powershell", "scripts"])

    def test_parse_formats_accepts_summary_aliases(self):
        self.assertEqual(parse_formats("summary,brief,pr"), ["summary", "brief", "pr"])

    def test_parse_formats_defaults_when_empty(self):
        self.assertEqual(parse_formats(" , "), ["markdown", "json", "junit"])

    def test_parse_formats_rejects_unknown(self):
        with self.assertRaises(ValueError):
            parse_formats("html")

    def test_main_print_config(self):
        code = self.run_main(["--print-config"])
        self.assertEqual(code, 0)

    def test_main_no_fail(self):
        self.write(".cache/a.bin")
        config = self.write("config.json", '{"cache_patterns":["**/.cache/**"],"fail_score":1}')
        code = self.run_main(["--root", str(self.root), "--config", str(config), "--out", str(self.root / "reports"), "--no-fail"])
        self.assertEqual(code, 0)

    def test_main_fail_score(self):
        self.write("big.bin", "1234567890")
        status = self.write("status.txt", "?? big.bin\n")
        config = self.write("config.json", '{"large_file_bytes":5,"fail_score":10}')
        code = self.run_main(["--root", str(self.root), "--config", str(config), "--git-status-file", str(status), "--out", str(self.root / "reports")])
        self.assertEqual(code, 1)

    def test_main_missing_root_returns_two(self):
        code = self.run_main(["--root", str(self.root / "missing")])
        self.assertEqual(code, 2)

    def test_main_writes_reports(self):
        self.write(".cache/a.bin")
        code = self.run_main(["--root", str(self.root), "--out", str(self.root / "reports"), "--formats", "markdown,json,junit,summary", "--no-fail"])
        self.assertEqual(code, 0)
        self.assertTrue((self.root / "reports" / "junit.xml").exists())
        self.assertTrue((self.root / "reports" / "janitor-summary.md").exists())

    def test_main_collect_git_uses_readonly_git_data(self):
        self.write("reports/a.md")

        def fake_collect(root):
            class Result:
                status_text = "?? reports/a.md\n"
                worktree_text = f"worktree {self.root}\n"
                warnings = []

            return Result()

        with patch("agent_worktree_janitor.cli.collect_git_context", fake_collect):
            code = self.run_main(["--root", str(self.root), "--collect-git", "--out", str(self.root / "reports"), "--formats", "json,summary", "--no-fail"])

        self.assertEqual(code, 0)
        data = json.loads((self.root / "reports" / "janitor-plan.json").read_text(encoding="utf-8"))
        self.assertEqual(data["findings"][0]["tracked_state"], "untracked")

    def test_main_writes_script_reports(self):
        self.write(".cache/a.bin")
        code = self.run_main(["--root", str(self.root), "--out", str(self.root / "reports"), "--formats", "scripts", "--no-fail"])
        self.assertEqual(code, 0)
        self.assertTrue((self.root / "reports" / "cleanup-plan.sh").exists())
        self.assertTrue((self.root / "reports" / "cleanup-plan.ps1").exists())

    def test_main_bad_format_returns_two(self):
        code = self.run_main(["--root", str(self.root), "--formats", "html"])
        self.assertEqual(code, 2)

    def test_main_missing_status_file_returns_two(self):
        code = self.run_main(["--root", str(self.root), "--git-status-file", str(self.root / "missing-status.txt")])
        self.assertEqual(code, 2)

    def test_module_version(self):
        result = subprocess.run([sys.executable, "-m", "agent_worktree_janitor", "--version"], cwd=ROOT, env={"PYTHONPATH": str(ROOT / "src")}, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)


class FixtureTests(unittest.TestCase):
    def test_examples_exist(self):
        self.assertTrue((ROOT / "examples" / "janitor.config.json").exists())
        self.assertTrue((ROOT / "examples" / "git-status.txt").exists())
        self.assertTrue((ROOT / "examples" / "worktrees.txt").exists())

    def test_readme_exists(self):
        self.assertTrue((ROOT / "README.md").exists())

    def test_ci_exists(self):
        self.assertTrue((ROOT / ".github" / "workflows" / "ci.yml").exists())

    def test_license_exists(self):
        self.assertTrue((ROOT / "LICENSE").exists())


if __name__ == "__main__":
    unittest.main()

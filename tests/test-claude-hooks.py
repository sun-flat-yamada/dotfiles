#!/usr/bin/env python3
"""
tests/test-claude-hooks.py
==============================================================================
Unit tests for the session hooks in .claude/hooks/ other than the permission
guard: worktree-guard.py and set-git-author.py. Each test builds throwaway git
repositories in a temporary directory.

Run directly (the hyphenated file name is not importable by unittest discovery):

    python tests/test-claude-hooks.py -v
"""

from __future__ import annotations

import importlib.util
import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
HOOKS_DIR = REPO_ROOT / ".claude" / "hooks"
LOCAL_ENV = {}
CLOUD_ENV = {"CLAUDE_CODE_REMOTE": "true"}


def load_hook(file_name: str, module_name: str):
    spec = importlib.util.spec_from_file_location(module_name, HOOKS_DIR / file_name)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


worktree_guard = load_hook("worktree-guard.py", "worktree_guard")
set_git_author = load_hook("set-git-author.py", "set_git_author")


def run_git(directory: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(directory), *args], check=True, stdout=subprocess.PIPE, universal_newlines=True
    ).stdout.strip()


def make_repository(root: Path) -> Path:
    main = root / "main"
    main.mkdir()
    run_git(main, "init", "-q", "-b", "main")
    run_git(main, "config", "user.name", "Test")
    run_git(main, "config", "user.email", "test@example.com")
    (main / ".gitignore").write_text("*.local\n.claude/worktrees/\n")
    (main / "tracked.txt").write_text("x\n")
    run_git(main, "add", ".")
    run_git(main, "commit", "-q", "-m", "init")
    return main


class GuardTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.main = make_repository(self.root)
        self.linked = self.main / ".claude" / "worktrees" / "feature"
        run_git(self.main, "worktree", "add", "-q", "-b", "feature", str(self.linked))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def run_guard(self, mode: str, event: dict, environ=None) -> dict:
        stdout = io.StringIO()
        env = LOCAL_ENV if environ is None else environ
        worktree_guard.main([mode], io.StringIO(json.dumps(event)), stdout, env)
        return json.loads(stdout.getvalue()) if stdout.getvalue() else {}

    def edit(self, path: Path, cwd: Path, tool: str = "Edit") -> dict:
        event = {"tool_name": tool, "tool_input": {"file_path": str(path)}, "cwd": str(cwd)}
        return self.run_guard("pre-tool-use", event)

    def bash(self, command: str, cwd: Path) -> dict:
        event = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(cwd)}
        return self.run_guard("pre-tool-use", event)

    def assertDenied(self, result: dict) -> None:
        self.assertEqual(result["hookSpecificOutput"]["permissionDecision"], "deny")

    def assertAllowed(self, result: dict) -> None:
        self.assertEqual(result, {})


class WorktreeGuardFileTests(GuardTestCase):
    def test_denies_tracked_file_edit_in_main_checkout(self):
        self.assertDenied(self.edit(self.main / "tracked.txt", self.main))

    def test_denies_new_file_in_main_checkout(self):
        self.assertDenied(self.edit(self.main / "new" / "file.md", self.main, tool="Write"))

    def test_denies_relative_path_in_main_checkout(self):
        self.assertDenied(self.edit(Path("tracked.txt"), self.main, tool="MultiEdit"))

    def test_allows_ignored_file_in_main_checkout(self):
        self.assertAllowed(self.edit(self.main / "settings.local", self.main))

    def test_allows_edit_in_linked_worktree(self):
        self.assertAllowed(self.edit(self.linked / "tracked.txt", self.linked))

    def test_allows_path_outside_repository(self):
        self.assertAllowed(self.edit(self.root / "outside.txt", self.main))

    def test_allows_when_disabled_by_variable(self):
        event = {"tool_name": "Edit", "tool_input": {"file_path": str(self.main / "tracked.txt")}}
        self.assertAllowed(self.run_guard("pre-tool-use", event, {"CLAUDE_ALLOW_MAIN_CHECKOUT": "1"}))

    def test_allows_in_cloud_session(self):
        event = {"tool_name": "Edit", "tool_input": {"file_path": str(self.main / "tracked.txt")}}
        self.assertAllowed(self.run_guard("pre-tool-use", event, CLOUD_ENV))


class WorktreeGuardShellTests(GuardTestCase):
    def test_denies_branch_changing_git_commands_in_main_checkout(self):
        for command in (
            "git checkout -b topic",
            "git switch topic",
            "git commit -m x",
            "git -c core.pager=cat rebase origin/main",
            "git --no-pager stash",
            "cd sub && git pull",
        ):
            with self.subTest(command=command):
                self.assertDenied(self.bash(command, self.main))

    def test_allows_read_only_git_in_main_checkout(self):
        for command in ("git status", "git log --oneline", "git diff", "git worktree list", "git fetch origin"):
            with self.subTest(command=command):
                self.assertAllowed(self.bash(command, self.main))

    def test_allows_git_commit_in_linked_worktree(self):
        self.assertAllowed(self.bash("git commit -m x", self.linked))

    def test_ignores_other_tools(self):
        event = {"tool_name": "Read", "tool_input": {"file_path": str(self.main / "tracked.txt")}}
        self.assertAllowed(self.run_guard("pre-tool-use", event))


class WorktreeGuardSessionStartTests(GuardTestCase):
    def test_tells_claude_to_enter_a_worktree_in_main_checkout(self):
        result = self.run_guard("session-start", {"cwd": str(self.main)})
        self.assertEqual(result["hookSpecificOutput"]["hookEventName"], "SessionStart")
        self.assertIn("EnterWorktree", result["hookSpecificOutput"]["additionalContext"])

    def test_silent_in_linked_worktree(self):
        self.assertAllowed(self.run_guard("session-start", {"cwd": str(self.linked)}))

    def test_silent_outside_repository(self):
        self.assertAllowed(self.run_guard("session-start", {"cwd": str(self.root)}))


class WorktreeGuardInputTests(unittest.TestCase):
    def test_fails_open_on_invalid_input(self):
        for raw in ("", "not json", "[]"):
            with self.subTest(raw=raw):
                stdout = io.StringIO()
                self.assertEqual(worktree_guard.main(["pre-tool-use"], io.StringIO(raw), stdout, LOCAL_ENV), 0)
                self.assertEqual(stdout.getvalue(), "")

    def test_ignores_unknown_mode(self):
        stdout = io.StringIO()
        worktree_guard.main(["unknown"], io.StringIO("{}"), stdout, LOCAL_ENV)
        self.assertEqual(stdout.getvalue(), "")


class SetGitAuthorTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        run_git(self.repo, "init", "-q")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def local_identity(self) -> str:
        result = subprocess.run(
            ["git", "-C", str(self.repo), "config", "--local", "--get", "user.email"],
            stdout=subprocess.PIPE,
            universal_newlines=True,
        )
        return result.stdout.strip()

    def test_sets_owner_identity_in_cloud_session(self):
        set_git_author.main({**CLOUD_ENV, "CLAUDE_PROJECT_DIR": str(self.repo)})
        self.assertEqual(self.local_identity(), set_git_author.AUTHOR_EMAIL)
        self.assertEqual(run_git(self.repo, "config", "--local", "user.name"), set_git_author.AUTHOR_NAME)

    def test_leaves_local_machine_unchanged(self):
        set_git_author.main({"CLAUDE_PROJECT_DIR": str(self.repo)})
        self.assertEqual(self.local_identity(), "")


class SettingsRegistrationTests(unittest.TestCase):
    def test_hooks_are_registered_in_project_settings(self):
        settings = json.loads((REPO_ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
        commands = [
            hook["command"]
            for groups in settings["hooks"].values()
            for group in groups
            for hook in group["hooks"]
        ]
        for script in ("set-git-author.py\"", "worktree-guard.py\" session-start", "worktree-guard.py\" pre-tool-use"):
            with self.subTest(script=script):
                self.assertTrue(any(script in command for command in commands))


if __name__ == "__main__":
    os.environ.pop("CLAUDE_CODE_REMOTE", None)
    unittest.main()

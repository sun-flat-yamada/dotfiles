#!/usr/bin/env python3
"""
.claude/hooks/worktree-guard.py
==============================================================================
Keeps parallel Claude Code sessions from colliding in the main checkout.

  session-start : when a session starts in the main checkout, tells Claude to
                  enter a worktree before changing tracked files.
  pre-tool-use  : denies Edit/Write/MultiEdit/NotebookEdit on tracked (not
                  ignored) paths of the main checkout, and git commands run
                  there that switch its branch, commit, or rewrite its files.

Does nothing in cloud sessions (CLAUDE_CODE_REMOTE=true), where each session
has its own clone, or when CLAUDE_ALLOW_MAIN_CHECKOUT=1 (set it in
.claude/settings.local.json to work without a worktree for a while).
Fails open: if the input or git cannot be read, the tool call goes ahead.
See docs/guides/claude-code-settings-guide.md. Zero dependencies (Python 3.8+).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from typing import Mapping, NamedTuple, Optional, Sequence, TextIO

GUIDE = "docs/guides/claude-code-settings-guide.md"
MODE_SESSION_START = "session-start"
MODE_PRE_TOOL_USE = "pre-tool-use"
FILE_TOOLS = frozenset({"Edit", "Write", "MultiEdit", "NotebookEdit"})
SHELL_TOOLS = frozenset({"Bash", "PowerShell"})
BLOCKED_GIT = re.compile(
    r"\bgit\s+(?:(?:-c\s+\S+|-C\s+\S+|--?[\w-]+(?:=\S+)?)\s+)*"
    r"(checkout|switch|commit|merge|rebase|reset|stash|restore|cherry-pick|revert|am|pull)\b"
)


class Checkout(NamedTuple):
    top: str
    is_main: bool


def same_path(a: str, b: str) -> bool:
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


def git(directory: str, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", directory, *args],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        universal_newlines=True,
    ).stdout.strip()


def checkout_of(directory: str) -> Optional[Checkout]:
    """Return the checkout that holds directory, or None outside a repository."""
    current = os.path.abspath(directory)
    while not os.path.exists(current):
        parent = os.path.dirname(current)
        if parent == current:
            return None
        current = parent
    try:
        lines = git(
            current, "rev-parse", "--path-format=absolute", "--show-toplevel", "--git-dir", "--git-common-dir"
        ).splitlines()
    except (OSError, subprocess.CalledProcessError):
        return None
    if len(lines) != 3:
        return None
    top, git_dir, common_dir = lines
    return Checkout(top=top, is_main=same_path(git_dir, common_dir))


def is_ignored(top: str, relative: str) -> bool:
    try:
        git(top, "check-ignore", "-q", "--", relative.replace(os.sep, "/"))
        return True
    except (OSError, subprocess.CalledProcessError):
        return False


def session_start(event: dict) -> Optional[dict]:
    checkout = checkout_of(event.get("cwd") or os.getcwd())
    if not checkout or not checkout.is_main:
        return None
    return {
        "hookSpecificOutput": {
            "hookEventName": "SessionStart",
            "additionalContext": (
                f"This session started in the main checkout ({checkout.top}). Other sessions may be "
                "working in the same folder. Call EnterWorktree before changing any file tracked by git "
                "(see " + GUIDE + ")."
            ),
        }
    }


def deny(reason: str) -> dict:
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }


def check_file_tool(tool_input: dict, cwd: str) -> Optional[dict]:
    target = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not target:
        return None
    absolute = os.path.realpath(os.path.join(cwd, target))
    checkout = checkout_of(os.path.dirname(absolute))
    if not checkout or not checkout.is_main:
        return None
    try:
        relative = os.path.relpath(absolute, os.path.realpath(checkout.top))
    except ValueError:  # another drive on Windows
        return None
    if relative.startswith(os.pardir) or os.path.isabs(relative):
        return None
    # Ignored files (.claude/settings.local.json, *.local) belong to no branch, so editing them is safe.
    if is_ignored(checkout.top, relative):
        return None
    return deny(
        f"Do not change the tracked file {relative} in the main checkout ({checkout.top}): parallel "
        "sessions share it. Call EnterWorktree first (see " + GUIDE + ")."
    )


def check_shell_tool(tool_input: dict, cwd: str) -> Optional[dict]:
    match = BLOCKED_GIT.search(tool_input.get("command") or "")
    if not match:
        return None
    checkout = checkout_of(cwd)
    if not checkout or not checkout.is_main:
        return None
    return deny(
        f"Do not run git {match.group(1)} in the main checkout ({checkout.top}): it changes the branch "
        "or files that parallel sessions share. Call EnterWorktree and run it there (see " + GUIDE + ")."
    )


def pre_tool_use(event: dict) -> Optional[dict]:
    tool = event.get("tool_name")
    tool_input = event.get("tool_input") or {}
    cwd = event.get("cwd") or os.getcwd()
    if not isinstance(tool_input, dict):
        return None
    if tool in FILE_TOOLS:
        return check_file_tool(tool_input, cwd)
    if tool in SHELL_TOOLS:
        return check_shell_tool(tool_input, cwd)
    return None


def is_disabled(environ: Mapping[str, str]) -> bool:
    return environ.get("CLAUDE_CODE_REMOTE") == "true" or environ.get("CLAUDE_ALLOW_MAIN_CHECKOUT") == "1"


def main(
    argv: Optional[Sequence[str]] = None,
    stdin: TextIO = sys.stdin,
    stdout: TextIO = sys.stdout,
    environ: Optional[Mapping[str, str]] = None,
) -> int:
    args = sys.argv[1:] if argv is None else argv
    if is_disabled(os.environ if environ is None else environ):
        return 0
    try:
        event = json.load(stdin)
    except (ValueError, OSError):
        return 0
    if not isinstance(event, dict) or not args:
        return 0
    handlers = {MODE_SESSION_START: session_start, MODE_PRE_TOOL_USE: pre_tool_use}
    handler = handlers.get(args[0])
    result = handler(event) if handler else None
    if result:
        json.dump(result, stdout)
    return 0


if __name__ == "__main__":
    sys.exit(main())

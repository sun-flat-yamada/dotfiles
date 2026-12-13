#!/usr/bin/env python3
"""
.claude/hooks/set-git-author.py
==============================================================================
SessionStart hook: in Claude Code cloud sessions, author commits as the owner.

The cloud container's global Git identity is "Claude <noreply@anthropic.com>",
which makes GitHub list "claude" as a contributor. This hook sets the
repository-local identity to the owner's GitHub noreply address instead.

Runs only in the cloud (CLAUDE_CODE_REMOTE=true); local machines keep their own
identity. Cloud threads of a Claude project do not run repository hooks: set
the identity in the cloud environment's setup script there instead.
Fails open: if git cannot be run, the session starts unchanged. Zero
dependencies (Python 3.8+).
"""

from __future__ import annotations

import os
import subprocess
import sys
from typing import Mapping, Optional

AUTHOR_NAME = "Youhei Yamada"
AUTHOR_EMAIL = "51235130+sun-flat-yamada@users.noreply.github.com"
REMOTE_FLAG = "CLAUDE_CODE_REMOTE"


def is_cloud_session(environ: Mapping[str, str]) -> bool:
    return environ.get(REMOTE_FLAG) == "true"


def set_identity(project_dir: str) -> None:
    for key, value in (("user.name", AUTHOR_NAME), ("user.email", AUTHOR_EMAIL)):
        subprocess.run(
            ["git", "-C", project_dir, "config", "--local", key, value],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )


def main(environ: Optional[Mapping[str, str]] = None) -> int:
    env = os.environ if environ is None else environ
    if not is_cloud_session(env):
        return 0
    project_dir = env.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    try:
        set_identity(project_dir)
    except OSError:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())

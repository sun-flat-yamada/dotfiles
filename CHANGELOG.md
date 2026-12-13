---
title: "Changelog — sun-flat-yamada/dotfiles"
description: "All notable changes to sun-flat-yamada/dotfiles following Keep a Changelog and Semantic Versioning."
category: "documentation"
type: "changelog"
status: "active"
date: 2026-10-22
updated: 2026-12-13
lang: "en"
tags: ["changelog", "release", "dotfiles"]
---

# Changelog

All notable changes to `sun-flat-yamada/dotfiles` will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed
- **Codex, Gemini CLI, and Cursor CLI are now generated** from the canonical permission definition (`.codex/rules/permission-policy.rules`, `.gemini/policies/permission-policy.toml`, `.cursor/cli.json`). Rules that the shared pattern fields cannot express live in the canonical file under `native.codex`, `native.gemini`, and `native.cursor`.
- Canonical additions that reach every tool: `launchctl load` / `systemctl enable` (N-03), `diskpart` / `vssadmin` (N-05), `git fetch|pull|ls-remote ext::` and `-enc` PowerShell payloads (N-06), `gh api …/protection` (N-08), `gh api …/actions/secrets` (N-07), and deleting agent transcripts with `rm` (N-12).
- Antigravity renders a glob as a word prefix only when it ends in a space and `*`; other globs become `command(regex:…)`.

### Added
- **Claude Code session hooks** (`.claude/hooks/set-git-author.py`, `.claude/hooks/worktree-guard.py`, tests in `tests/test-claude-hooks.py`): cloud sessions commit as the owner instead of `Claude <noreply@anthropic.com>`, and local parallel sessions are kept out of the main checkout (edits to tracked files and branch-changing `git` commands are denied until the session enters a worktree). Adopted from the owner's book repositories; see `docs/guides/claude-code-settings-guide.md`.
- **Claude Code settings**: `attribution.sessionUrl: false` (project and global) drops the `Claude-Session` trailer and session URL; the project settings also pin `language: "japanese"` and `worktree.baseRef: "fresh"` / `worktree.bgIsolation: "worktree"`.
- **Canonical permission definition** (`.agents/permissions/permission-policy.json`) and **generator** (`scripts/sync-permissions.py` with `--check`, `--write`, `--report`, `--install-antigravity`): one tool-neutral pattern list per rule ID, rendered into each tool's own format. CI fails when a generated file drifts.
- **New enforcement targets**: GitHub Copilot CLI (`.github/hooks/permission-guard.json`, generated `--deny-tool` / `--deny-url` flags), Kiro (`config/ai/kiro/permissions.yaml`, manifest item `ai.kiro_permissions`), and Antigravity (`.agents/hooks.json`, generated `permissions` block).
- **Guard hook** accepts Copilot CLI and Antigravity hook payloads and answers in their formats with `--format copilot` / `--format antigravity`.
- **AI agent permission policy, November 2026 revision** (`.agents/rules/permission-rules-general.md`):
  - New rules `N-12` (audit trail tampering), `C-HITL-09` (starting a nested agent session such as `claude -p` or `codex exec`), and `C-HITL-10` (git configuration that runs a program, such as `core.fsmonitor` and `core.sshCommand`).
  - New evaluation principles 7 to 9: check what will run rather than what was written, give a second route the same gate, and treat repository-supplied configuration as code.
  - `N-01`, `N-03`, `N-04`, `N-05`, `N-06`, `N-08`, `N-09`, and `C-HITL-07` now cover AI tool credential stores, password managers, Windows elevation and persistence, agent API endpoint overrides (`ANTHROPIC_BASE_URL`), decoded payloads piped into an interpreter, `gh api` routes to merge and branch protection, making a repository public, and plugin or extension installs.
- **Guard hook** (`.claude/hooks/permission-guard.py`): resolves ANSI-C quoting and line continuations, inspects inline `python -c` / `node -e` code that shells out, compares paths the way Windows opens them (trailing dot, case, `::$DATA`), and recognizes PowerShell cmdlets.
- **Claude Code**: `PowerShell(...)` deny and ask rules, `sandbox.network.deniedDomains`, and more credential paths and variables hidden from the sandbox.
- **Tests**: Codex `match` / `not_match` examples and Gemini regex loader constraints are now checked in `tests/test-permission-guard.py`.

### Changed
- The permission lists in `.claude/settings.json` and `.vscode/settings.json` are now generated from the canonical definition. Claude Code gains `Edit(/.git/config)` and `Edit(/.git/hooks/**)` ask rules; its `.env` read denies are written as `**/.env`, `**/.env.*`, `**/*.env`, and the unsupported `!` exception entries are removed.
- Codex, Gemini, Cursor, and VS Code enforcement files carry the same additions as the canonical policy.
- The global Claude Code settings (`config/ai/claude/settings.json`) deny reads of the same credential stores as the project policy.
- `docs/guides/ai-permission-guide.md` records the persona review, ten incidents from September to November 2026, and the options that were considered and not adopted.

## [1.0.0] - 2026-10-22

### Added
- **Declarative Cross-Platform Dotfiles Engine (`scripts/dotfiles.py` & `config/manifest.json`)**:
  - Supports `windows`, `wsl`, `linux`, and `macos` targets across modular profiles (`full`, `core`, `git`, `wsl`, `terminal`, `shell`, `starship`, `editor`, `ai`, `packages`).
  - Idempotent `install` with `--dry-run`, automatic backup of drifted files (`~/.dotfiles-backup/<timestamp>/restore-manifest.json`), symlink-to-copy fallback on Windows, `status`, `rollback`, `doctor`, and `validate` subcommands.
  - Native bootstrap entrypoints (`install.ps1` for PowerShell 7, `install.sh` for POSIX/WSL2).
- **2026 Terminal & Shell Configurations**:
  - **WezTerm** (`config/wezterm/wezterm.lua`, `config/wezterm/keybinds.lua`): WebGPU front-end, `Dark 2026` palette, Nerd Font fallback chain (`Hack Nerd Font Mono Regular`, `HackGen Console NF Regular`), custom powerline tab renderer, and multiplexer leader keybindings (`Ctrl+q`).
  - **Windows Terminal** (`config/windows-terminal/settings.fragment.json`): `Dark 2026` color scheme and PowerShell 7 profile fragment.
  - **PowerShell 7** (`config/powershell/Microsoft.PowerShell_profile.ps1`): Sub-50ms startup with lazy-loaded `zoxide`/`mise` stubs, PSReadLine predictive `ListView`, and secret-safe history filter blocking API keys/tokens from disk persistence.
  - **Zsh & Bash** (`config/shell/.zshrc`, `.bashrc`, `.aliases`): XDG base directory compliance, WSL2 clipboard/browser bridge (`clip.exe`, `wslview`), daily-cached completions, and secret-safe history filter.
  - **Starship** (`config/starship/starship.toml`): Cross-shell prompt styled in the `Dark 2026` palette (`#a94dc1`, `#ffd866`, `#00B3BD`, `#78e8c6`).
- **Git & WSL2 Configurations**:
  - **Git** (`config/git/.gitconfig`, `.gitignore_global`, `.gitattributes_global`, `.gitconfig.local.example`): 2026 Git best practices (`merge.conflictStyle = zdiff3`, `diff.algorithm = histogram`, `rebase.updateRefs = true`, `rerere.enabled = true`, `core.fsmonitor = true`, `branch.sort = -committerdate`).
  - **WSL2** (`config/wsl/.wslconfig`, `wsl.conf`): Mirrored networking mode, `dnsTunneling`, `autoMemoryReclaim=dropcache`, and `sparseVhd=true`.
- **Editor & Multi-AI Coding Agent Global Configurations**:
  - **VS Code** (`config/vscode/settings.json`, `keybindings.json`, `extensions.json`): `Dark 2026` workbench customizations, Japanese word segmenter, `Shift+Enter` chat submit protection, and AI hook bindings.
  - **Multi-AI Agents** (`config/ai/`): Unified global instructions (`~/.agents/AGENTS.md`, `~/.claude/CLAUDE.md`, `~/.claude/settings.json`, `~/.config/ccstatusline/settings.json`, `~/.gemini/GEMINI.md`, `~/.codex/config.toml`).
- **Declarative Package Manifests (`packages/`)**:
  - WinGet DSC (`packages/winget/configuration.winget`), Scoop (`packages/scoop/scoopfile.json`), `mise` (`packages/mise/config.toml`), and Homebrew (`packages/homebrew/Brewfile`).
- **Governance, Security & Cross-Platform CI**:
  - Dual-OS GitHub Actions workflow (`ubuntu-latest` + `windows-latest`), Gitleaks zero-leak scanning, AI Agent Permission Guard (`A/C/N` tiers), and unit/integration test suites (`tests/test-dotfiles.py`).

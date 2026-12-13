---
title: "Claude Code Settings Guide - dotfiles"
description: "Claude Code の共有設定（.claude/settings.json）とグローバル設定のうち、権限以外の項目（AI の署名、応答言語、コミットの作者、worktree による並行セッションの分離）の意図と使い方をまとめたガイド。"
category: "guide"
type: "how-to"
status: "active"
date: 2026-12-13
updated: 2026-12-13
lang: "ja"
tags:
  - "claude-code"
  - "settings"
  - "hooks"
  - "worktree"
---

# Claude Code 設定ガイド

権限（`permissions`、`sandbox`、`permission-guard.py`）は [ai-permission-guide.md](ai-permission-guide.md) が扱う。
この文書は、それ以外の Claude Code の設定を扱う。
内容は 2026 年 12 月時点の Claude Code の公式ドキュメント（[Settings](https://code.claude.com/docs/en/settings-reference)、[Projects](https://code.claude.com/docs/en/claude-projects)）で確かめた。
`sun-flat-yamada/specifying-requirements-and-domain-modeling` と同 `-alt-manga` の `.claude/settings.json` から、ほかのリポジトリでも使える項目を取り込んだものである。

## 1. 設定の置き場所

| ファイル | 効く範囲 | 管理 |
| :--- | :--- | :--- |
| `.claude/settings.json` | このリポジトリ（テンプレートから作るリポジトリにも引き継ぐ） | 権限の部分は生成物。それ以外は手で書く |
| `config/ai/claude/settings.json` | 手元の全リポジトリ（`~/.claude/settings.json` に配置。manifest の `ai.claude_settings`） | 手で書く |

クラウドのセッションは `~/.claude/settings.json` を読まない。
プロジェクトのクラウドスレッドは、リポジトリの `.claude/settings.json` のフック、権限、`env` も読まない（2 節、4 節の注を参照）。

## 2. AI の署名を付けない

| キー | 値 | 意味 |
| :--- | :--- | :--- |
| `attribution.commit` | `""` | コミットに `Co-Authored-By` の行を付けない |
| `attribution.pr` | `""` | PR 本文に `Generated with Claude Code` の行を付けない |
| `attribution.sessionUrl` | `false` | クラウドと Remote Control のセッションで、コミットの `Claude-Session` 行と PR 本文の claude.ai の URL を付けない |
| `includeCoAuthoredBy` | `false` | 非推奨のキー。`attribution` を読めない古い版のために残す |

`attribution` を `false` 1 つで書く方法もあるが、v2.1.281 より前の Claude Code は設定ファイルごと読み飛ばすため、使わない。
プロジェクトのクラウドスレッドでは設定ファイルが効かないため、プロジェクトの指示にも同じことを書いておく。

## 3. 応答言語

`language` を `"japanese"` にする。
グローバル設定にもあるが、クラウドのセッションはグローバル設定を読まないため、リポジトリの設定にも書く。

## 4. コミットの作者（`set-git-author.py`）

クラウドのコンテナの Git の作者は `Claude <noreply@anthropic.com>` であり、GitHub の Contributors に `claude` が載る。
SessionStart のフック `.claude/hooks/set-git-author.py` が、リポジトリの `user.name` と `user.email` をオーナーの GitHub noreply アドレスに設定する。

- `CLAUDE_CODE_REMOTE=true`（クラウド）のときだけ動く。手元のマシンは自分の設定を使う。
- テンプレートから別のオーナーのリポジトリを作るときは、`AUTHOR_NAME` と `AUTHOR_EMAIL` を書き換える。
- **プロジェクトのクラウドスレッドではフックが動かない。** プロジェクトの環境（Project settings > Environment）のセットアップスクリプトに、次を書いておく。

```bash
git config --global user.name "Youhei Yamada"
git config --global user.email "51235130+sun-flat-yamada@users.noreply.github.com"
```

## 5. 並行セッションの分離（worktree）

同じリポジトリで複数の Claude Code のセッションを手元で並行して動かすと、作業ツリーのファイル、ブランチの切り替え、ステージが衝突する。
セッションごとに worktree（`.claude/worktrees/<名前>/`、`.gitignore` 済み）を使って分ける。

| キー | 値 | 意味 |
| :--- | :--- | :--- |
| `worktree.baseRef` | `"fresh"` | 新しい worktree を最新の `origin/<既定のブランチ>` から切る |
| `worktree.bgIsolation` | `"worktree"` | バックグラウンドのセッションは、`EnterWorktree` を呼ぶまでメインのチェックアウトを編集できない |

どちらも現在の既定値だが、5.1 節のフックの前提であるため、明示して固定する。

### 5.1 メインのチェックアウトを守るフック（`worktree-guard.py`）

`bgIsolation` は対話のセッションと `git` のコマンドを止めない。
`.claude/hooks/worktree-guard.py` がそれを補う。

| 時点 | 動き |
| :--- | :--- |
| SessionStart | メインのチェックアウトで始まったら、ファイルを変える前に `EnterWorktree` を呼ぶよう Claude に伝える |
| PreToolUse（Edit、Write、MultiEdit、NotebookEdit） | メインのチェックアウトで Git が管理するファイルの変更を止める。`.gitignore` 済みのファイル（`.claude/settings.local.json`、`*.local`）とリポジトリの外は止めない |
| PreToolUse（Bash、PowerShell） | メインのチェックアウトで、ブランチや作業ツリーを変える `git` のサブコマンド（`checkout`、`switch`、`commit`、`merge`、`rebase`、`reset`、`stash`、`restore`、`cherry-pick`、`revert`、`am`、`pull`）を止める |

- クラウドのセッション（`CLAUDE_CODE_REMOTE=true`）では何もしない。セッションごとに別の clone があるためである。
- 入力や `git` を読めないときは止めない。コマンドの検査は文字列の照合であり、`cp` やリダイレクトでの書き込みは止まらない。
- 一時的にメインのチェックアウトで作業するときは、`.claude/settings.local.json`（Git 管理外）の `env` に `"CLAUDE_ALLOW_MAIN_CHECKOUT": "1"` を書き、終わったら消す。

### 5.2 始め方と片付け

| 環境 | 始め方 |
| :--- | :--- |
| ターミナル | `claude --worktree <名前>`（`-w`） |
| 動いているセッション | Claude に「worktree で作業して」と頼む。Claude は `EnterWorktree` を使う |
| デスクトップアプリ | セッションを始める前に、フォルダの設定で **Worktree** を有効にする |
| クラウドのセッション | 不要 |

Claude Code が作るブランチは `worktree-<名前>` になる。最初の push の前に `git branch -m feat/<内容>` などで [git-rules-commit.md](../../.agents/rules/git-rules-commit.md) の名前に直す。
PR がマージされたら `git worktree remove .claude/worktrees/<名前>` と `git branch -d <ブランチ>` で片付ける。

## 6. 取り込まなかった項目

| 項目 | 理由 |
| :--- | :--- |
| `env.BASH_DEFAULT_TIMEOUT_MS: "120000"` | 既定値と同じ |
| 参照元の `permissions` | このリポジトリの権限ポリシー（[permission-rules-general.md](../../.agents/rules/permission-rules-general.md)）が上位互換。`npm run …` や Gmail の MCP ツールの許可はリポジトリ固有 |
| `session-start.sh`（PDF ビルドの準備） | リポジトリ固有 |

## 7. 確認

```bash
python tests/test-claude-hooks.py -v
python scripts/sync-permissions.py --check
```

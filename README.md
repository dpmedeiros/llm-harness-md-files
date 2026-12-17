# llm-harness-md-files

Personal global instructions for coding agents. The instructions and docs are plain Markdown that any harness reading `AGENTS.md` can use. `install.sh` installs them into any config directory; the `CLAUDE.md` it writes matters only to Claude Code. The repository includes guidance for writing, reviewing and styling code and a statistical fingerprint of my writing voice.

## Writing and design plugins

- Install Engineering Writing for documentation, technical explanations and other engineering communication. [Engineering Writing installation](https://github.com/dpmedeiros/agent-engineering-writing-plugin#install-the-skills)
- Install Design Walkthrough for architectural reduction reviews. [Design Walkthrough installation](https://github.com/dpmedeiros/agent-design-walkthrough-plugin#install-in-codex)

## Install

Every harness needs the same two links in its config directory: `AGENTS.md` and the `dpmedeiros-llm-harness/` directory it points to. The paths in `AGENTS.md` are relative to its own directory, so the two must sit side by side.

### Claude Code

Run `./install.sh` from the repo root. It makes both links in `~/.claude` and makes sure `~/.claude/CLAUDE.md` holds the line `@AGENTS.md`. Without that import, Claude Code loads `~/.claude/AGENTS.md` only in repos that have no `CLAUDE.md` of their own. To install into another Claude Code config directory, pass it: `./install.sh <dir>`.

Rerunning is safe, and each run prints one line per entry:

- **Links:** `unchanged` when already correct, `linked` when created or replaced. A wrong or dangling symlink is replaced.
- **`CLAUDE.md`:** `created` when missing, `updated` when the import line was appended (the rest of the file is kept), `unchanged` when it already has the line.
- **Refusal:** the script exits 1 without changing anything when either link name is a real file or directory, when `CLAUDE.md` is a directory or a symlink, or when `CLAUDE.md` needs the import line but isn't writable.

`sh tests/install_test.sh` runs the script's tests against temporary directories.

Personal rules shared by Codex and Claude Code can live in a private user instruction file. For example, Claude’s user-level `CLAUDE.md` can import the existing Codex user policy by absolute path alongside the shared harness import. Scope host-specific setup to its host.

### Other agents

Run `./install.sh <config-dir>` with the harness's config directory. It makes the same two links, and the `CLAUDE.md` it also writes there is harmless, because only Claude Code reads it. It refuses when a real file or directory is already at `AGENTS.md` or `dpmedeiros-llm-harness`, so move an existing `AGENTS.md` aside first. If the harness reads its global instructions from a different file name, link `AGENTS.md` under that name too. The script's tests cover arbitrary directories, but it hasn't been tried with another harness.

## Hooks plugin (Claude Code)

The repository is also a Claude Code plugin, `harness-gate`, whose hooks enforce the rules in `AGENTS.md` that a script can check. The Codex package is described below.

Install Harness Gate from the shared marketplace. If you installed it from this repository's old marketplace, remove that copy before installing from the shared catalog. [Agent Plugin Marketplace](https://github.com/dpmedeiros/agent-plugin-marketplace)

```sh
claude plugin marketplace add dpmedeiros/agent-plugin-marketplace
claude plugin install harness-gate@agent-plugin-marketplace
```

Start a new session to load the hooks.

The whole repository ships with the plugin. Apply the [plugin version rules](dpmedeiros-llm-harness/SKILL_AUTHORING.md#plugin-versions) to `plugin.json` and `.claude-plugin/plugin.json`. After the shared marketplace points to a new version, refresh the marketplace and update the plugin.

```sh
claude plugin marketplace update agent-plugin-marketplace
claude plugin update harness-gate@agent-plugin-marketplace
```

- **Read the guide first.** An agent's first code edit is denied until it has read `CODE_STYLE.md` and the applicable language guide. Architecture changes follow the detailed standard. The same gate covers editing an agent instruction file (`SKILL_AUTHORING.md`): a skill file, `AGENTS.md`, `CLAUDE.md`, a Markdown file directly under `agents/` or `commands/`, or a Markdown file under `hooks/` or `dpmedeiros-llm-harness/`. It also covers dispatching a coding agent (`references/implementation.md`) and running a code or security review skill (`CLEAN_CODE.md` and `CLEAN_ARCHITECTURE.md`). The project’s design transition owns architectural critique.
- **Delegate code edits.** The main thread gets a prompt before it edits a code file.
- **No `javap`.** The Bash tool denies it and points at the sources-jar procedure.
- **New scripts need tests.** `git commit` prompts when a recognized new script has no associated staged test and no test file in the git index names it. The hook checks script entry points, conventional test names and, for scripts those leave uncovered, test files that contain the script's file name. The test writer and actual test run establish behavior.

Read checks record access to a guide. The independent reviewer and its consumer own the findings and verdict. Human-facing reports follow the writing skill and retain the original reviewer’s attribution. The hook fails open: an internal error allows the call and prints a warning. Known gaps:

- Edits made through Bash.
- Typing `/code-review` in Claude Code starts a review without the `Skill` tool event. The reviewer must apply both review standards at that entry point.
- `javap` hidden inside `bash -c` or `$(...)`, or placed after options such as `sudo -u root`.
- The new-script check, when `git add` runs in the same command as `git commit` or the commit runs in another directory.

`python3 -I -m unittest discover -s tests -p '*_test.py'` runs the hook's tests. `sh tests/links_test.sh` checks that every relative link in the docs resolves, and `sh tests/links_checker_test.sh` tests that checker.

`evals/` holds six cases that run real sessions with and without the plugin and score the difference with `claude plugin eval`. They are billed runs, so [evals/README.md](evals/README.md) gives the command and a cost estimate.

## Hooks plugin (Codex)

`harness-gate` blocks `javap` command segments before Codex runs them through its Bash tool. The hook points to the Maven sources-jar procedure. It uses the command parser described above and shares its limits for nested shell commands and substitutions.

```sh
codex plugin marketplace add dpmedeiros/agent-plugin-marketplace --ref main
codex plugin add harness-gate@agent-plugin-marketplace
```

Start a new session. In Codex Desktop, select **Review hooks** in the composer or open **Settings → Hooks**. In the interactive CLI, use `/hooks`. Review the Bash hook there before trusting it. If it does not appear, check that `harness-gate@agent-plugin-marketplace` is installed and that its displayed source ends in `hooks/codex/hooks.json`. If Codex marks the hook as changed after a plugin update, review the new definition before trusting it. [Codex hook trust](https://learn.chatgpt.com/docs/hooks#review-and-trust-hooks)

The harness instructions and installed skills document guide reads, delegation, reviews, plan exit, and staged tests. The original Codex hook release deferred enforcement of those rules. The standalone Engineering Writing plugin supplies its own session-start hook. [Supported and deferred rules](codex-hook-plugin-plan.md#codex-01750-implementation-scope)

## What's in the repo

- `AGENTS.md` holds the top-level rules and routes tasks to the relevant skills and guides in `dpmedeiros-llm-harness/`.
- [Code review](skills/code-review/SKILL.md) applies the shared standards to local changes and GitHub or GitLab reviews. [Inspect Java dependencies](skills/inspect-java-dependencies/SKILL.md) uses source JARs and versioned documentation.
- `dpmedeiros-llm-harness/CODE_STYLE.md` has language-agnostic defaults for writing and refactoring code, with test-authoring rules in `dpmedeiros-llm-harness/code-style/testing.md`.
- `dpmedeiros-llm-harness/CLEAN_CODE.md` is a cribbed summary of Robert C. Martin's *Clean Code*, used as a review checklist. `CLEAN_ARCHITECTURE.md` states the *Clean Architecture* principles as the standard that code edits and reviews follow.
- `dpmedeiros-llm-harness/SKILL_AUTHORING.md` has the rules for writing Claude Code skill files.
- `voice-fingerprint.sanitized.json` is the voice fingerprint described below.

## Voice fingerprint

`voice-fingerprint.sanitized.json` describes how I write as numbers and short notes, so the [humanizer skill](https://github.com/adelaidasofia/humanizer) can rewrite AI-sounding drafts toward my style instead of toward generic clean prose. It was computed from 32 files and about 17,800 words of my own writing.

### Sources

The samples fall into seven registers, because my PR descriptions, chat messages and talk scripts don't sound alike:

- 4 PR descriptions
- 11 Jira tickets and comments (3 were too short for the indexer, so the stats cover 8)
- 34 Mattermost messages in 3 files
- 6 technical design and spec docs (about 9,760 words, with template headers and code stripped)
- 3 pieces of fiction
- 8 talk scripts (2 are excerpts, and scripture quotes inside them are not my voice)
- 4 Spanish talk outlines (1,458 words after removing quotes and pasted publication text). They sit in their own `talks_es` register and are not counted in the totals above, which cover the other six registers.

### How it was derived

1. `voice-indexer.py`, a stdlib-only Python script from the [humanizer skill](https://github.com/adelaidasofia/humanizer) by adelaidasofia (MIT license), read the samples and computed the statistics: sentence length (mean, standard deviation, 25th, 50th and 75th percentiles), paragraph length, punctuation per sentence or per 100 words (commas, colons, semicolons, parentheticals, em dashes, ellipses), connector frequency per 1,000 words, the most common sentence-opening words, vocabulary richness (type-token ratio), and the share of Spanish words.
2. The script's output blends the six English registers, which understates engineering prose, so the same statistics were recomputed per register and merged into a `registers` section. Chat gets its own sentence endings per message, since the indexer merges messages that lack final punctuation.
3. Each register also got `markers` (patterns to match), `avoid` (patterns to keep out) and sometimes a `caution`. These are qualitative notes written from reading the samples, not computed values.
4. This published copy had work-specific content removed: the most common content words, opening words that were domain terms, coworker names and internal system names. The style statistics and the register notes are otherwise unchanged.

### Setting up your own

1. Install the humanizer skill from the Claude official marketplace. On other harnesses, install it from the [GitHub repo](https://github.com/adelaidasofia/humanizer).
2. The marketplace install includes `voice-indexer.py`, but only in the plugin cache (`~/.claude/plugins/cache/anthropic-plugin-directory/humanizer-adelaidasofia/<version>/`), not at the `~/.claude/skills/humanizer/` path the skill tells you to run it from. Copy it to `~/.claude`. On other harnesses, download it from the GitHub repo.
3. Run the skill and ask Claude to set up a fingerprint. It needs a corpus of your writing, so have the files ready. It will write `voice-fingerprint.json` to your `~/.claude` (or wherever) directory and use it in `/humanizer` skill invocations.

### Limits

- Some registers are small. The PR register is 4 files and 640 words, and `talks_es` is 4 files and 1,458 words, so their statistics move a lot with each added sample.
- A few Jira samples read like AI-assisted drafts, and the `jira` register's `caution` says so.
- The spec stats come from PDF text and some co-authored docs, so the mean sentence length is inflated. Use the median and 75th percentile.
- The fingerprint measures surface style. It doesn't capture whether the content is right.

# Harness Gate

Harness Gate checks changes to agent instructions and helps you inspect Java dependencies. Install it from the shared marketplace to use the skills and hooks in Codex or Claude Code.

| Task | Skill |
| --- | --- |
| Check changes to agent instructions or plugin packages | [Check instruction and plugin changes](skills/check-instruction-and-plugin-changes/SKILL.md) |
| Inspect a Java dependency | [Inspect Java dependencies](skills/inspect-java-dependencies/SKILL.md) |

For coding standards, review standards and the Claude Code hooks that apply them, install [Independent Implementation](https://github.com/dpmedeiros/agent-independent-implementation-plugin#install). Use [Engineering Writing](https://github.com/dpmedeiros/agent-engineering-writing-plugin#install-the-skills) for review reports and handoffs and [Design Walkthrough](https://github.com/dpmedeiros/agent-design-walkthrough-plugin#install-in-codex) for design critique.

## Install in Claude Code

```sh
claude plugin marketplace add dpmedeiros/agent-plugin-marketplace
claude plugin install harness-gate@agent-plugin-marketplace
```

Start a new session to load the hooks.

- **Instruction edits.** The edit hook requires a recorded read of [Skill and plugin authoring](dpmedeiros-llm-harness/SKILL_AUTHORING.md) before editing an agent instruction file through Claude Code’s edit tools. This covers skills and their references, `AGENTS.md`, `CLAUDE.md`, agent and command Markdown, and Markdown under hooks or the bundled guide directories. Edits made through Bash are outside this check.
- **Java dependency inspection.** The Bash hook blocks direct `javap` commands and gives the matching Maven sources-jar procedure. It covers recognized command segments and has limited visibility into nested commands such as `bash -c` and command substitution.

A completed Read event records access to an instruction guide. The agent still has to apply the guide. A hook that encounters an internal error allows the call and prints a warning.

## Install in Codex

```sh
codex plugin marketplace add dpmedeiros/agent-plugin-marketplace --ref main
codex plugin add harness-gate@agent-plugin-marketplace
```

Start a new session. In Codex Desktop, select **Review hooks** in the composer or open **Settings → Hooks**. In the interactive CLI, use `/hooks`. Review the Bash hook from `hooks/codex/hooks.json` before trusting it. The hook checks `javap`. The instruction-check skill guides authoring in Codex. [Codex hook trust](https://learn.chatgpt.com/docs/hooks#review-and-trust-hooks)

## Verify a change

Apply the [plugin version rules](dpmedeiros-llm-harness/SKILL_AUTHORING.md#plugin-versions) to both manifests.

```sh
python3 -IB -m unittest discover -s tests -p '*_test.py'
sh tests/links_test.sh
sh tests/links_checker_test.sh
```

[Hosted Java hook evaluations](evals/README.md) compare model behavior with and without the plugin.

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

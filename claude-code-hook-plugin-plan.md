# Plan: turn the enforceable rules in AGENTS.md into hooks

## Context

You asked which rules in `AGENTS.md`, and the files it links, a hook can enforce deterministically. Ten behaviors qualify, plus one plain test. Each has an observable trigger (a tool name, a file path, a command) and a condition a script can check.

Every gate is a proxy. A hook can prove that a `Read` call happened or that a path matched. It can't prove the guide was followed. Everything else needs judgment about intent or quality, or belongs in a project's own linter.

The plan ships the ten behaviors as a Claude Code plugin in this repo, with one script and one rule table. The inventory comes first because it is the answer; the design follows.

## Rule inventory

Verdicts: **Gate** (a hook can deny or ask), **Inject** (a hook delivers content), **Linter** (enforce in each project's own tooling), **Judgment** (needs a human or model to decide).

### AGENTS.md

| Lines | Rule                                                                                     | Verdict                 | Why                                                                                                                                                                              |
|-------|------------------------------------------------------------------------------------------|-------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 1     | No sycophancy                                                                            | Judgment                | Quality of an answer. A phrase scan catches "Great question" and little else, and WRITING.md says to use judgment, not a checklist.                                              |
| 3     | Paths are relative to AGENTS.md                                                          | Test                    | Links and anchors resolve or they don't. New `tests/links_test.sh`.                                                                                                              |
| 5-6   | Prefer the org Jira CLI over MCP                                                         | Judgment (not included) | The CLI covers only part of the MCP surface, so a blanket MCP deny would break JQL search and attachments. Denying the MCP read tool would turn "prefer" into "always"; skipped. |
| 8-9   | Read SKILL_AUTHORING.md before editing a skill file                                      | Gate                    | Trigger: an Edit/Write path that is `SKILL.md` or sits under `skills/<name>/`. Check: this agent has read the file.                                                              |
| 8-9   | Use `/skill-creator` "unless otherwise stated"                                           | Judgment                | The exception is your say-so, which a hook can't see.                                                                                                                            |
| 8-9   | Don't read it unless working on a skill                                                  | Judgment                | A negative with no observable trigger.                                                                                                                                           |
| 11-12 | Read CODE_STYLE.md, CLEAN_ARCHITECTURE.md and `code-style/<lang>.md` before editing code | Gate                    | Per agent, before its first code edit. Language file required only when it exists.                                                                                               |
| 14-16 | Code edits go to separate agents, including through skills                               | Gate (`ask`)            | Trigger: a main-thread Edit/Write to a code file.                                                                                                                                |
| 14-16 | Read implementation.md before writing code or dispatching a coding agent                 | Gate                    | Trigger: an Agent dispatch of `general-purpose`, `claude` or a custom type.                                                                                                      |
| 18-20 | Read WRITING.md before the first reply                                                   | Inject                  | A SessionStart hook prints it. It is the only way to cover chat replies. Lives in the writing plugin repo.                                                                       |
| 18-20 | Use the skill for all writing                                                            | Judgment                | Quality of prose.                                                                                                                                                                |
| 22-24 | Learn from clarification                                                                 | Judgment                | The trigger is the user's confusion.                                                                                                                                             |
| 26-28 | Sync documents at checkpoints                                                            | Judgment                | The trigger is "a coherent topic is settled". Plan mode is already the approval gate.                                                                                            |
| 30-31 | Independent design judgment                                                              | Judgment                |                                                                                                                                                                                  |
| 33-35 | Reduction review before proposing a design                                               | Gate (proxy)            | "Proposing" isn't observable. `ExitPlanMode` is.                                                                                                                                 |
| 37-39 | Transitive removal                                                                       | Judgment                |                                                                                                                                                                                  |
| 41-43 | Read CLEAN_CODE.md and CLEAN_ARCHITECTURE.md before a review                             | Gate                    | Trigger: a Skill call of a review skill. Typed `/code-review` is a gap.                                                                                                          |
| 45-50 | No `javap`                                                                               | Gate                    | Parse the Bash command. A plugin can't ship permission rules, and the docs don't say whether deny rules split `a && b`.                                                          |
| 45-50 | Check the official docs                                                                  | Judgment                |                                                                                                                                                                                  |
| 52-53 | Review MRs in a worktree, not through per-file MCP calls                                 | Judgment                | The tool names also serve non-review uses, and some reviewer agents list them among their own tools.                                                                             |

### Linked docs

| Source                                                   | Rule                                                                              | Verdict             | Why                                                                                                                                                                                                           |
|----------------------------------------------------------|-----------------------------------------------------------------------------------|---------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| implementation.md 3                                      | See the test fail before implementing                                             | Judgment            | Needs the test command, its output and why it failed. A hook sees none of that reliably.                                                                                                                      |
| implementation.md 5-9                                    | Test writer, implementer and fixer are distinct; the implementer can't edit tests | Judgment (deferred) | `agent_id` and `agent_type` exist, but nothing says which agent holds which role. A ledger could stop one agent from editing both tests and production code. It couldn't tell the implementer from the fixer. |
| implementation.md 11-20                                  | Reading lists, model choice, resume vs new, compaction                            | Judgment            | Line 15 contradicts the per-agent read gate; see step 5.                                                                                                                                                      |
| clarification.md                                         | Learn from confusion; sync checkpoints                                            | Judgment            | Same as AGENTS.md 22-28.                                                                                                                                                                                      |
| CODE_STYLE.md 13-14, 52-74; javascript.md 3-17           | 120 columns, named functions, nesting of 1, braces                                | Linter              | ESLint `max-len`, `func-style`, `max-depth`, `curly` or the stack's equivalents. CODE_STYLE.md defers to a codebase's lint config, and a hook would override it.                                              |
| CODE_STYLE.md 92-102                                     | No sleeps or polling loops                                                        | Linter              | Sonar-style rules flag `Thread.sleep`. Documented exceptions exist.                                                                                                                                           |
| CODE_STYLE.md 104-106; testing.md 5-14                   | Given/When/Then names                                                             | Linter              | Name patterns differ per framework.                                                                                                                                                                           |
| CODE_STYLE.md 108-110; testing.md 16-22                  | New scripts get tests in the same change                                          | Gate (`ask`)        | Commit-time check: a staged new script with no staged test file. It guesses test paths, so `ask`.                                                                                                             |
| CODE_STYLE.md 16-50, 76-90, 112-121; javascript.md 19-42 | Spacing, responsibilities, outcomes, destructured params                          | Judgment            | Needs meaning or types.                                                                                                                                                                                       |
| SKILL_AUTHORING.md                                       | Progressive disclosure, one home per rule                                         | Judgment            |                                                                                                                                                                                                               |
| CLEAN_CODE.md, CLEAN_ARCHITECTURE.md                     | Review checklists                                                                 | Judgment            | The dependency rule is testable per project with an ArchUnit-style test, not by a harness hook.                                                                                                               |

### ~/.claude/CLAUDE.md (imports AGENTS.md)

| Rule                                                                      | Verdict  | Why                                                                                                                                        |
|---------------------------------------------------------------------------|----------|--------------------------------------------------------------------------------------------------------------------------------------------|
| State the pick, run one review skill                                      | Judgment | Counting skills per request needs a request boundary.                                                                                      |
| Append `## Clean code and architecture` after a non-mattpocock review     | Gate     | Stop hook, once the rule moves into AGENTS.md (step 5): a review skill ran this turn and the final message lacks the heading. Blocks once. |
| Add both guides to the Standards sub-agent's sources; consult the advisor | Judgment | One is the contents of a prompt; the other isn't reliably visible.                                                                         |

## Design

### Packaging

You chose a plugin inside this repo, laid out like your writing plugin.

- `.claude-plugin/marketplace.json` (source `./`) and `.claude-plugin/plugin.json`.
- `hooks/hooks.json` registers `hooks/harness_gate.py` for PostToolUse (`Read|Skill`), PreToolUse (`Edit|Write|MultiEdit|NotebookEdit|Agent|Skill|ExitPlanMode|Bash`) and Stop.
- The script resolves docs under `${CLAUDE_PLUGIN_ROOT}/dpmedeiros-llm-harness/`. It matches reads by path suffix, so a read through the `~/.claude/dpmedeiros-llm-harness` link and a read of the plugin copy both count.
- `install.sh` and its tests don't change.

### Mechanism

- Python 3 stdlib only, parseable under 3.9, with importable `decide_*` functions. The Bash segment parser is written from scratch. Nothing is copied from the org's internal plugins, because this repo is public.
- A ledger records what each agent has read or invoked. PostToolUse writes `<tmp>/llm-harness-gate/<session_id>/<agent_id or main>.json`. PreToolUse reads the calling agent's file. It uses only documented fields (`session_id`, `agent_id`, `tool_input`). The docs don't define `transcript_path` for subagent calls, so no transcript scanning.
- The review marker is scoped to one turn, keyed by `prompt_id` if the probe confirms the field, otherwise consumed by the first Stop that checks it. Without that, every later turn in the session would be blocked. `stop_hook_active` only guards one continuation. A review reported through `ReportFindings` has no text to carry a heading, so that path is exempt.
- Denials say what to read and give the path, for example `~/.claude/dpmedeiros-llm-harness/CODE_STYLE.md`. The model reads it and retries.
- Any internal error allows the call and prints a visible `systemMessage`, as the org guardrail does. These gates are discipline aids, not security controls, so I'm not setting `onFailure: block`, which the docs summary mentioned but I couldn't confirm.

### Rule table

| Trigger                                                                                        | Requirement                                                                       | Decision                                           |
|------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------|----------------------------------------------------|
| Edit/Write/MultiEdit/NotebookEdit, main thread, code extension                                 | Delegate to an agent                                                              | `ask`                                              |
| Same, any agent                                                                                | Read CODE_STYLE.md, CLEAN_ARCHITECTURE.md and `code-style/<lang>.md` if it exists | `deny`                                             |
| Edit/Write on `SKILL.md` or `skills/<name>/**`                                                 | Read SKILL_AUTHORING.md                                                           | `deny`                                             |
| Agent with `general-purpose`, `claude`, a custom type or no type                               | Read implementation.md                                                            | `deny`                                             |
| Skill matching `code-review` or `security-review`                                              | Read CLEAN_CODE.md and CLEAN_ARCHITECTURE.md                                      | `deny`                                             |
| ExitPlanMode                                                                                   | Invoke `*:architectural-reduction-review` or read its SKILL.md                    | `deny`                                             |
| Bash running `javap`, in any segment of a compound command                                     | None                                                                              | `deny`, pointing at the sources-jar procedure      |
| Bash `git commit` with a staged new script and no staged test file                             | None                                                                              | `ask`                                              |
| Stop after a non-mattpocock review skill, final message lacks `## Clean code and architecture` | Add the section                                                                   | `block` once per turn, honoring `stop_hook_active` |

On the main thread, a missing read outranks the `ask`: the agent reads the guides first, then the edit prompts. The Stop row's exempt skill (`mattpocock-skills:code-review`, which receives the guides as standards sources) is data in the rule table.

"Code extension" is an explicit allowlist (`.java .kt .js .jsx .ts .tsx .mjs .cjs .py .sh .go .rs` and similar). Docs and config files aren't code. The language file is looked up by name, so adding `code-style/python.md` later turns on its gate with no script change.

### Reduction review

- **One script and one table, not one hook per rule.** The rules share one pattern: trigger, then a required read.
- **No gate for prose edits or commits.** The SessionStart injection already puts WRITING.md in context and fires again after compaction.
- **No transcript scanning.** `transcript_path` is undefined for subagent calls.
- **No role agents or test/production ledger.** Deferred; the implementer/fixer split isn't observable.
- **Known cost kept:** AGENTS.md says to follow a project's own procedure when it has one. A hook can't detect that, so the gates still require the default file. Each costs one short read.
- **Independent review:** the advisor reviewed the approach before drafting and the finished plan after. The second pass found the review-marker scoping and the public-repo problem; both are fixed above and below.

## Your decisions

- **Main-thread code edits:** `ask`. In auto mode the classifier may answer an `ask`, so the step 0 probe checks that.
- **Subagent reads:** every agent reads both guides before its first code edit. That contradicts implementation.md line 15, which says to paste excerpts instead. Step 5 reconciles the two.
- **Packaging:** plugin inside this repo.
- **Extras:** all four. WRITING.md at session start, the ExitPlanMode gate, the review heading check, and the new-script test check.
- **Heading rule placement:** both repos are public, and the rule only exists in your private CLAUDE.md. You chose to move it into AGENTS.md first, so the plugin enforces a rule its own repo documents. Once it's there, the matching bullet in your CLAUDE.md duplicates it. I'll point that out but won't edit your private file.
- **PRs:** one against `agent-engineering-writing-plugin` and one against this repo, as in steps 6 and 7.
- **Double reads:** your direction is to avoid them. The plan makes the WRITING.md instruction conditional, adds one once-per-session sentence to AGENTS.md, and keeps the gate-backed "read X" lines. That last part is my call, not yours; see "Avoiding double reads".

## Avoiding double reads

You asked that a hook-enforced read not also be driven by guidance, or the file gets read twice. The two kinds of hook need different handling.

- **Inject (WRITING.md):** the SessionStart hook delivers the file, so the instruction to read it is redundant in Claude Code. Make it conditional instead of deleting it, because AGENTS.md and the skill also serve harnesses without the plugin. The skill's "Read the guide" step and WRITING.md line 8 become: WRITING.md must be in context before the first reply; the Claude Code plugin loads it; otherwise read it. Keep "reread when the file changes or you need to check a passage".
- **Gate (CLEAN_CODE.md, CLEAN_ARCHITECTURE.md, CODE_STYLE.md and the rest):** keep the instruction. A gate only denies after a failed call, and the instruction is what makes the denial rare. Without the plugin it is also the only enforcement. The double-read risk is real for CLEAN_ARCHITECTURE.md, which two rules ask for (writing code, reviewing code). The ledger stops the hook from asking twice, but not the instruction.
- **One sentence covers both kinds.** Add it once near the top of AGENTS.md: read a referenced file once per session, and skip the read when its content is already in your context. That is the single home for the rule, so none of the individual "read X" lines changes. It's imperfect after compaction, where the model has to judge what it still holds, which is the part you said is hard to quantify. The ledger can't help there either: it still says "read".

If you'd rather delete the gate-backed "read X" lines outright, say so. The cost is a denied call on the first edit or review in each session, and no read at all in harnesses without the plugin.

## Known gaps

- Gates prove a read happened, not that the guide was followed. After compaction the ledger still says "read".
- Edits through Bash (`sed -i`, `cat >`) skip the Edit/Write matchers.
- A typed `/code-review` skips the Skill tool. The plan covers it through `UserPromptExpansion` only if the probe shows that event carries the command name and can block.
- A fork has its own `agent_id` but inherits its parent's context. It's exempt if `agent_type` identifies it; otherwise it re-reads, about 5k tokens.
- A hook-level `ask` is only as strong as the permission mode.

## Steps

Implementation follows your own rule: separate agents for tests, implementation and fixes, with the test failing first. Each agent gets a reading list: CODE_STYLE.md, CLEAN_ARCHITECTURE.md and `code-style/testing.md`, plus the specification.

0. **Probe.** A throwaway logging hook, not shipped, records stdin for: a main-thread Read; a subagent Read and Edit (`agent_id`, `agent_type`, `transcript_path`); a fork; `Skill` as a PreToolUse matcher; a typed slash command (`UserPromptExpansion`); `ExitPlanMode`; Agent dispatch fields; `prompt_id` on Stop; and a review reported through `ReportFindings`. It also checks whether a deny reason reaches the model, whether the classifier answers an `ask`, and whether `${CLAUDE_PLUGIN_DATA}` exists. If `Skill` isn't matchable, I drop the review gate and the ExitPlanMode gate and tell you.
1. **Tests first.** The test-writing agent writes stdlib `unittest` tests named `given_..._when_..._then_...`, with cases that must not trigger (`grep javap notes.txt`, a `.md` edit, a read of the wrong file). It runs them and shows the failure. I verify before moving on.
2. **Implement.** A second agent writes `hooks/harness_gate.py` and `hooks/hooks.json` to pass the tests, without changing them.
3. **Fix.** A third agent handles failures and review findings. A read-only reviewer checks the result against the reduction review above.
4. **Links test.** `tests/links_test.sh`, in the repo's POSIX sh style, resolves every relative link and `#anchor` in `AGENTS.md` and `dpmedeiros-llm-harness/**/*.md`. Same three-agent flow.
5. **Docs.** Add a README section for installing the plugin, with a note that hooks are Claude Code-only. Make two edits to your shared guidance and show you both diffs before saving. First, amend implementation.md line 15 so each code-editing agent reads the two guides itself and gets pasted excerpts only for the specification. Second, add the heading rule to AGENTS.md's Code Reviews section in generic words: after a review skill reports, append the findings from applying CLEAN_CODE.md and CLEAN_ARCHITECTURE.md as `## Clean code and architecture`, unless the skill already received those guides as standards sources. Third, add the once-per-session sentence from "Avoiding double reads" near the top of AGENTS.md.
6. **Writing plugin PR.** You asked for a PR against `dpmedeiros/agent-engineering-writing-plugin`. Clone it into a new empty scratch directory (or use your checkout if you point me to one). Branch from `main`, add `hooks/hooks.json` with a SessionStart command that prints `${CLAUDE_PLUGIN_ROOT}/skills/engineering-writing/WRITING.md`, and follow that repo's version and release-note convention. It has both a root `plugin.json` and `.claude-plugin/plugin.json`, so bump them together. The hook changes behavior for everyone who installs the plugin, so the PR body states the cost: about 2k tokens of context per session, and again after each compaction. The same PR rewrites the skill's "Read the guide" step and WRITING.md line 8 as described in "Avoiding double reads". The hook itself is a manifest with no script, so it needs no unit test. Verify with `claude --plugin-dir` that the guide shows up in a fresh session and again after `/compact`. Commit, push the branch and open the PR with `gh`.
7. **This repo's PR.** You asked for a PR here too. Branch from `main` (the repo is on `main` now), commit steps 1-5 in logical commits, push the branch and open the PR against `main`. The body covers the hook table, the two decisions that changed existing guidance (the implementation.md line 15 amendment and the per-agent read gate), the checks run and anything left unrun, such as the typed `/code-review` gap if the probe rules it out.
8. **Registration.** Adding the marketplace and plugin to `~/.claude/settings.json` waits for your go-ahead. It edits your global config, and the PRs don't need it.

Both PRs go through the engineering-writing guide for the titles and bodies, with the Claude Code attribution line at the end of each body and the co-author trailer on each commit. I'll show you each PR body before opening it, since a PR is public once it exists.

Both repos are public. Neither PR body nor the README mentions org-internal names, tool names or paths. If a git step is refused by a local guardrail, don't work around it; ask the owner to run it.

## Verification

- `python3 -I -m unittest discover -s tests -p '*_test.py'`, `sh tests/links_test.sh` and the existing `sh tests/install_test.sh` all pass.

What I can run non-interactively (`claude -p --plugin-dir <repo>` in a scratch repo):

- A subagent editing a `.py` file with no reads is denied, reads both guides, and the retry succeeds.
- `cd /tmp && javap Foo` is denied; `grep javap notes.txt` isn't.
- `ExitPlanMode` is denied before the reduction-review skill runs and allowed after.
- Malformed stdin lets the tool call through and shows a warning.
- A fork's behavior, if the probe shows `agent_type` identifies it.
- With the writing plugin loaded, a fresh session shows WRITING.md in context and the transcript has no `Read` of it. After `/compact` the SessionStart hook fires again (the probe confirms the `compact` source).

What you run in an interactive session, because `-p` can't prompt:

- A main-thread `.py` edit shows the `ask` prompt after the guides are read.
- In auto mode, whether the classifier answers that `ask` for you.
- A typed `/code-review` followed by a reply without the heading, if the probe shows `UserPromptExpansion` can see the command.

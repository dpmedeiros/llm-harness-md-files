# Plan: enforce AGENTS.md rules with hooks in Codex

## Goal

`AGENTS.md` and the docs it links hold rules written for any coding agent. A few of them have an observable trigger (a tool call, a file path, a command) and a condition a script can check, so a hook can enforce them instead of relying on the model to remember. Build a Codex plugin that enforces those rules.

The Claude Code version of this plugin already exists in this repo. Under `hooks/` are four entry scripts (`record.py`, `read_gate.py`, `shell_guard.py`, `review_heading.py`) registered in `hooks/hooks.json`, and the shared modules they import: `gate_rules.py` (rule tables), `ledger_state.py` and `ledger_store.py` (the read ledger's logic and its storage), `shell_commands.py` (the command parser) and `hook_io.py` (the stdin and stdout protocol). `.claude-plugin/` packages it and the `tests/*_test.py` files cover it. Read them before you start. Reuse the shared modules and decision functions behind a small Codex adapter; write only the Codex parts (event parsing, output format, registration, packaging). What the Claude Code build observed about its hooks is a hint to check against Codex's documented behavior, not a fact about Codex.

Every gate is a proxy. A hook can prove that a file was read or a path matched. It can't prove the guide was followed.

## Read first

- `AGENTS.md`, then the docs it links under `dpmedeiros-llm-harness/`.
- `README.md` for how `install.sh` links `AGENTS.md` and the docs into a config directory.
- The `agent-engineering-writing-plugin` repo, `.agents/plugins/marketplace.json` and root `plugin.json`, for how a Codex plugin from this owner is packaged. Users install it with `codex plugin marketplace add <repo>` and `codex plugin add <name>@<marketplace>`.

## What a hook can enforce

Ten behaviors and one test. Tool names are generic: map each to Codex's equivalent.

| #   | Trigger                                                                                                                | Requirement                                                                                            | Decision                |
|-----|------------------------------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------|-------------------------|
| 1   | File-edit tool on a code file, main thread                                                                             | Delegate to a subagent                                                                                 | `ask`                   |
| 2   | File-edit tool on a code file, any agent                                                                               | That agent has read `CODE_STYLE.md`, `CLEAN_ARCHITECTURE.md` and `code-style/<lang>.md` when it exists | `deny`                  |
| 3   | File-edit tool on `SKILL.md` or `skills/<name>/**`                                                                     | Has read `SKILL_AUTHORING.md`                                                                          | `deny`                  |
| 4   | Subagent dispatch of a coding-capable type                                                                             | Has read `references/implementation.md`                                                                | `deny`                  |
| 5   | Skill call of a `code-review` or `security-review` skill                                                               | Has read `CLEAN_CODE.md` and `CLEAN_ARCHITECTURE.md`                                                   | `deny`                  |
| 6   | Plan-exit tool                                                                                                         | Has run the architectural reduction review skill or read its `SKILL.md`                                | `deny`                  |
| 7   | Shell command running `javap`, in any segment of a compound command                                                    | None. Point at the sources-jar procedure in `AGENTS.md`                                                | `deny`                  |
| 8   | Shell `git commit` with a staged new script and no staged test file                                                    | None                                                                                                   | `ask`                   |
| 9   | Turn ends after a review skill, final message lacks `## Clean code and architecture`                                   | Add the section                                                                                        | `block` once per review |
| 10  | Session start, and again after compaction                                                                              | Print an instruction to read the engineering-writing skill's `WRITING.md`                              | inject                  |
| 11  | Not a hook: a test that every relative link and `#anchor` in `AGENTS.md` and `dpmedeiros-llm-harness/**/*.md` resolves |                                                                                                        | `tests/links_test.sh`   |

Row 9 enforces a rule that `AGENTS.md` now states in its Code Reviews section. Row 10 belongs in the writing plugin repo, not here. It prints an instruction rather than the file because Claude Code truncates injected hook output at about 10,000 characters, and `WRITING.md` is 12.5 KB. Check Codex's limit before choosing.

"Code file" is an explicit extension allowlist (`.java .kt .js .jsx .ts .tsx .mjs .cjs .py .sh .go .rs` and similar). Docs and config aren't code. The language file is found by name, so adding `code-style/python.md` later turns on its gate with no script change. When the main thread hasn't read the guides, the read check outranks the `ask`.

### What not to hook

Don't try these. Each needs judgment about intent or quality, or belongs elsewhere.

- **Judgment:** no sycophancy, learning from clarification, document sync checkpoints, design review judgment, transitive removal, prose quality, the delegation-cost guidance, and TDD red-first (a hook can't see why a test failed).
- **Agent roles:** test writer, implementer and fixer being distinct. A hook could stop one agent from editing both tests and production code, but nothing says which agent holds which role. Deferred.
- **Style rules** (120 columns, nesting, braces, named functions, Given/When/Then names, no sleeps): each project's linter owns these. `CODE_STYLE.md` says to follow a codebase's own lint config, and a hook would override it.
- **Merge-request review without per-file API calls:** the tools also serve non-review uses.
- **Jira CLI over MCP:** "prefer" isn't "always", and the CLI covers only part of the MCP surface. Skipped.

## Step 0: check what Codex hooks can do

Don't assume Claude Code's behavior. Find Codex's hook documentation and probe the facts below with a throwaway logging hook that is never shipped. Write the findings to a file and adjust the table.

| Capability                                                                         | Needed by        | If Codex lacks it                                                                                                     |
|------------------------------------------------------------------------------------|------------------|-----------------------------------------------------------------------------------------------------------------------|
| Before-tool hook that can deny or ask, with a reason the model sees                | rows 1-8         | No gates. Keep only the injection and the links test.                                                                 |
| After-tool hook, to record reads and skill calls                                   | rows 2-6         | Scan the transcript, but only if its path is defined for the calling agent. Otherwise drop the per-agent read checks. |
| Calling-agent identity on tool events (main thread or which subagent)              | rows 1-2, ledger | Gate the main thread only, with one ledger.                                                                           |
| Matching on skill calls, subagent dispatch and plan exit                           | rows 4-6         | Drop each unmatched row.                                                                                              |
| Hooks fire inside subagents                                                        | rows 2-4         | As above.                                                                                                             |
| Session-start context injection that fires again after compaction                  | row 10           | Drop it and keep the "read it" instruction.                                                                           |
| End-of-turn hook that can block once, and a way to see a running background review | row 9            | Drop it.                                                                                                              |
| What a hook failure does (fail open or closed), and timeouts                       | all              | Wrap the script so any internal error allows the call and prints a visible warning.                                   |
| A plugin can ship hooks, and how a user registers them                             | all              | Document manual registration in the README.                                                                           |

A user-typed slash command or skill reference may skip the tool path that rows 5 and 9 watch. Record that as a known gap unless Codex exposes an event for it.

What the Claude Code build observed (version 2.1.321). Check each against Codex before relying on it:

- Tool events carry `agent_id` and `agent_type` only inside subagents, and a fork reports `agent_type: "fork"`. `prompt_id` is the same for a whole turn, but a background review reports in a later turn with a new one.
- A background fork's Skill result carries the task's `agentId`, and the end-of-turn event lists running background tasks (`background_tasks`, each with `id` and `status`). Both were seen in one interactive capture.
- The end-of-turn event carries the final message (`last_assistant_message`) and `stop_hook_active`, so row 9 needs no transcript scan. A block-once worked.
- A typed slash command fires its own event with the command name and doesn't call the Skill tool.
- The plan-exit tool is disabled in non-interactive mode, so only unit tests and an interactive run cover row 6.
- A hook `ask` in non-interactive mode comes back to the model as a refusal that quotes the reason. A deny reason reaches the model verbatim.

## Design

- **One rule table, one module per concern.** The read gates share one pattern, trigger then a required read, so they share a table. Keep every module to one reason to change: the rule tables, the ledger's logic, its storage, the shell parser and the hook protocol are separate modules. Register one script per event and tool route, so the hook configuration shows which rule runs when and a guard can be turned off on its own.
- **Core and adapter.** Keep the rule table and `decide_*` functions free of any harness's stdin or stdout format. A thin adapter per harness parses events and prints decisions.
- **Ledger.** After-tool events record what each agent has read or invoked, keyed by session and agent (`main` when there is no agent id). Before-tool events read the calling agent's record. Use only fields the docs define. Make the ledger append-only: parallel tool calls fire parallel hooks, and a read-modify-write file loses entries.
- **Match reads by path suffix**, such as `dpmedeiros-llm-harness/CODE_STYLE.md`, so a read through the installed link and a read of the plugin copy both count.
- **Keep the review open until its report is checked.** Record the review with the background task's id when the skill result has one. Skip the end-of-turn check while that task runs, check the next message, then close the review with a ledger entry. Without the close, every later turn in the session is blocked after a single review. Keying the review to one turn instead misses a report that arrives in a later turn.
- **Denials name the file and its path**, so the model reads it and retries.
- **Fail open, visibly.** These gates are discipline aids, not security controls.
- **Stdlib only.** Python 3 parseable under 3.9, unless Codex hooks need another language. Reuse the Claude Code build's shell-command parser, `bash_segments` in `hooks/shell_commands.py`: it splits on command separators, respects quotes, comments and line continuations, blanks heredoc bodies, drops redirections and strips `sudo`, `env` and `VAR=val` prefixes. Its known gaps (`bash -c "..."`, `$(...)`, options after `sudo`) carry over.
- **Packaging** mirrors the writing plugin: `.agents/plugins/marketplace.json` and a root `plugin.json`, plus wherever Codex expects hooks.

## Defaults the owner already chose

Keep these unless a Step 0 finding forces a change, and ask only then.

- Main-thread code edits get an `ask`, not a `deny`.
- Every agent reads the guides before its first code edit. `references/implementation.md` line 15 now says so.
- The plugin lives in this repo.
- The `## Clean code and architecture` rule lives in `AGENTS.md`, so row 9 enforces a documented rule. The plugin must only enforce rules its own repo documents.
- Gate-backed "read X" instructions stay, so the gate seldom fires and harnesses without the plugin still get the rule. `AGENTS.md` says to read a referenced file once per session and skip the read when its content is already in context. Only the `WRITING.md` instruction becomes conditional, because row 10 prompts the read.
- The owner wants the writing rules treated as high priority, so the model keeps them through compaction. The Claude Code instruction says so; do the same for Codex.

## Constraints

- This repo and the writing plugin repo are public. Don't use org-internal names, tool names or paths in code, tests, the README or PR text. Don't copy code from private plugins.
- Follow the rules in `AGENTS.md` for your own work: separate agents for test writing, implementation and fixes, with the test failing first. If Codex can't run separate agents, report that instead of combining the roles. Read `CODE_STYLE.md`, `CLEAN_ARCHITECTURE.md` and `code-style/testing.md` before writing code.
- Don't commit, push or open a PR unless the owner asks. Show a PR body before opening it.
- Show the owner each diff to `AGENTS.md` and `references/implementation.md` before saving it.

## Steps

0. **Capability check**, as above.
1. **Read the Claude Code plugin** in this repo: its rule tables (shared ones in `gate_rules.py`, the read gate's in `read_gate.py`), the `decide_*` functions in the entry scripts, the ledger modules and the tests. Keep the core as it is and add the Codex adapter beside it.
2. **Tests first.** A test-writing agent writes `unittest` tests named `given_<context>_when_<action>_then_<outcome>`. Include cases that must not trigger: `grep javap notes.txt`, a `.md` edit, a read of the wrong file, a second turn after a review. Run them and show the failure.
3. **Implement.** A second agent writes the script and hook registration to pass the tests without changing them.
4. **Fix and review.** A third agent handles failures and review findings. A read-only reviewer checks the result against the guides in `AGENTS.md` and the capability findings, and its brief names no suspected defects.
5. **Links test.** Already in the repo (`tests/links_test.sh` and its tests). Run it and don't rebuild it.
6. **Docs.** Add a README section for installing the Codex plugin. `AGENTS.md` and `references/implementation.md` already carry the shared guidance changes.
7. **Writing plugin.** Add the row 10 session-start instruction for Codex to `agent-engineering-writing-plugin`. The skill's "Read the guide" step and `WRITING.md` line 8 are already conditional in the Claude Code change there, so check that wording still reads correctly for Codex. State the per-session token cost in the PR.
8. **Registration.** Adding the plugin to the owner's Codex config waits for their go-ahead.

## Verification

- The unit tests, `sh tests/links_test.sh` and `sh tests/install_test.sh` pass.
- From a fresh install (`codex plugin marketplace add .`) in a scratch repo, using Codex's non-interactive mode:
  - A subagent editing a `.py` file with no reads is denied, reads the guides and succeeds on retry.
  - `cd /tmp && javap Foo` is denied, and `grep javap notes.txt` isn't.
  - The plan-exit tool is denied before the reduction review skill runs and allowed after.
  - Malformed hook input lets the call through and shows a warning.
- The owner runs in an interactive session: the `ask` prompt on a main-thread edit, and what the permission mode does to it.

## Questions for the owner

- If Codex can't identify the calling agent, is gating the main thread only acceptable?
- Should the Codex adapter live beside the Claude Code one in this repo, or in a separate directory?

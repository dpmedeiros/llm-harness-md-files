# Plan: enforce AGENTS.md rules with Codex hooks

**December 9, 2026.** Implemented and verified the supported hooks on Codex CLI 0.175.0 using a disposable `CODEX_HOME` and scripted responses. The guide-read, approval and review gates remain deferred.

## Codex 0.175.0 implementation scope

The harness baseline is `772d301edd02f2a742c91028ee889f4783e45cdd`. The runtime checks used Codex CLI 0.175.0 at release source `e238de1bcd1053af0d24da373a37391f5dd4df63`. [Codex release](https://github.com/openai/codex/releases/tag/rust-v0.175.0)

- **Harness gate (row 7).** The portable manifest registers a single Bash `PreToolUse` hook. It shares the Claude parser, `javap` decision and fail-open output. The installed hook blocked a compound command before its dummy `javap` ran. A grep for `javap` and a Markdown patch both completed. A scratch hook that fed malformed input to the installed script produced a visible warning and let the command run.
- **Guide reads and dispatch (rows 2–4).** In the discovery session, Bash calls that wrote the same bytes and exited with different statuses produced the same post-hook response string. The pinned source supplies `agent_id` for ordinary thread-spawned children and omits it for hosted-worker tool events that share the root session ID. Defer guide-read enforcement until the runtime provides sufficient read and caller evidence. [Bash post-hook payload](https://github.com/openai/codex/blob/e238de1bcd1053af0d24da373a37391f5dd4df63/codex-rs/core/src/tools/context.rs#L479-L546) · [Tool-hook agent identity](https://github.com/openai/codex/blob/e238de1bcd1053af0d24da373a37391f5dd4df63/codex-rs/core/src/hook_runtime.rs#L1199-L1228)
- **Approvals and review workflow (rows 1, 5, 6, 8 and 9).** The pinned runtime rejects hook-initiated `ask`. It provides no supported event for the required skill activation, Plan mode exit or review delivery. The `harness-gate` package registers the Bash check for this release. [Approval output parser](https://github.com/openai/codex/blob/e238de1bcd1053af0d24da373a37391f5dd4df63/codex-rs/hooks/src/engine/output_parser.rs#L441-L470) · [Review lifecycle](https://github.com/openai/codex/blob/e238de1bcd1053af0d24da373a37391f5dd4df63/codex-rs/core/src/hook_runtime.rs#L484-L500)
- **Writing reminder (row 10).** The installed 0.4.1 portable package discovered no hooks. The standalone 0.4.2 source declares the path to its existing `SessionStart` hook. In a fresh install Codex listed one hook, accepted trust for its exact definition, and included the reminder in the next request at startup and after manual compaction. The cached guide path resolved. [Portable hook discovery](https://github.com/openai/codex/blob/e238de1bcd1053af0d24da373a37391f5dd4df63/codex-rs/core-plugins/src/loader.rs#L1185-L1251)
- **Tests (row 11).** The link checker is shared. The existing suite and seven added Codex tests passed on Python 3.14.10. The hook modules passed a Python 3.9 grammar check. A Python 3.9 runtime was unavailable.

The release test loaded the Bash check and the writing reminder in the same Codex session. A plugin can register multiple handlers, including handlers for the same event. [Codex hook configuration](https://learn.chatgpt.com/docs/hooks#config-shape)

The discovery and release checks used the installed Codex binary with a local scripted Responses endpoint. The source review and failed-read probe were sufficient to defer the guide hooks, so the discovery run omitted the child and skill probes. No paid model requests were made. The production Codex configuration and remote repositories were not changed.

## Goal and constraints

Use the existing Claude Code harness-gate policy and deterministic tests to enforce observable requirements from AGENTS.md. Keep Python 3.9-compatible standard-library code. A read or matching path is a proxy, not proof of comprehension or compliance. Hooks are discipline aids, not security controls. Fail open with a visible warning for internal errors. Do not add undocumented policy or silently strengthen existing approval requirements.

Read AGENTS.md and its linked guides, README.md, the existing hook modules and tests, and the writing plugin packaging before implementation. Follow the existing separate test-writer, implementer and fixer roles, red-first tests, independent read-only review with a neutral brief, and code/style guides. If these roles cannot be separated, report that. Do not use private plugin code or organization-internal details. Do not commit, push, open a PR, change the owner's Codex configuration or edit AGENTS.md / references/implementation.md without the approvals in the original plan. Show a PR body before opening a PR. Keep the written rules in place regardless of hook availability.

## Step 0A — documentation findings (complete)

Sources inspected:

- Original plan: https://github.com/dpmedeiros/llm-harness-md-files/blob/main/codex-hook-plugin-plan.md (blob cb1ead9a24f59862777adb4fa59390ab2d44e019).
- Claude PR #7: https://github.com/dpmedeiros/llm-harness-md-files/pull/7; merged December 8 at 20:16 UTC, merge a3e424cdab2b4321b2488ea88b0fb7bdf9ff9d48.
- Current main hook source: https://github.com/dpmedeiros/llm-harness-md-files/tree/main/hooks. The merge version and current main differ in recording and review lifecycle: merge used prompt_id, ReportFindings and a substring heading check; current main uses open-review task IDs, closes reviews at Stop and checks complete heading lines. Use current main as the implementation baseline and pin its commit before work begins.
- Writing plugin: https://github.com/dpmedeiros/agent-engineering-writing-plugin/tree/ca72f2105118c63cd0a82158e2a6c8c64c71d9b3. Its root manifest identifies version 0.4.1. The v0.4.1 tag did not resolve through GitHub; this commit's manifest, hook configuration, skill, guide and marketplace blobs match current main.
- Official hooks: https://developers.openai.com/codex/hooks (redirects to https://learn.chatgpt.com/docs/hooks), especially Tool coverage, Common input/output fields, PreToolUse, PostToolUse, SessionStart, SubagentStart/Stop and Stop.
- Packaging: https://developers.openai.com/plugins/build/plugins (bundled hooks).
- Skills: https://learn.chatgpt.com/docs/build-skills and https://learn.chatgpt.com/docs/customization/overview.
- Plan mode: https://learn.chatgpt.com/docs/developer-commands.
- Directory limitations: https://developers.openai.com/plugins/guides/submit-claude-plugin.

### Contract decisions

Codex 0.175.0 discovers a default `hooks/hooks.json` for legacy manifests. Portable manifests require an explicit hook declaration. Use a separate Codex registration file in this repo and reference it through `extensions.com.openai.hooks` in the root `plugin.json`. The quoted `CLAUDE_PLUGIN_ROOT` path is compatible, and `PLUGIN_ROOT` and `PLUGIN_DATA` are also available. Review the exact installed definition before trusting it. Distribute through the local Git marketplace.

PreToolUse and PostToolUse cover Bash (including exec_command), apply_patch and most local function tools including spawn_agent. Edit/Write and Agent are matcher aliases, not necessarily event tool names. Tool arguments and results differ by route. Shell results may arrive on completion via write_stdin. Hosted and specialized paths can be outside coverage. PreToolUse deny is compatible with the existing JSON serializer, but ask is parsed and unsupported; PermissionRequest cannot create an approval prompt on a call that needs none. Defer Codex hook enforcement for rows 1 and 8 until native ask is implemented; retain their written guidance and Claude behavior. Keep ASK in the shared decision model, translate it to no hook decision in Codex, and never serialize the unsupported value. Do not implement a stateful authorization workaround, replace ask with deny or advisory output, or install execution-policy prompt rules as a substitute. Execution-policy prefix matching governs sandbox approval and cannot express these dynamic conditions. Revisit the two rows only when a version-matched official contract supports hook-initiated approval.

SessionStart can inject stdout as developer context, including after root compaction. Default per-message output budget is roughly 2,500 tokens with spill/preview behavior; additionalContextLimit is configurable. Keep the short writing instruction. Stop supports last_assistant_message, stop_hook_active and turn_id, and accepts the existing block/reason shape as a continuation request. SubagentStop also supports continuation and exposes agent identity. Tool-event tables do not promise agent_id/agent_type; parent session_id is shared in subagent hooks. Do not interpret absent agent_id as proof of main-thread origin. Pre/PostModelRequest identity fields are not a documented join to individual tool calls. Do not use timestamps or turn_id alone as a join. Transcript format is unstable; do not ship transcript scraping. No documented equivalent of Claude Skill/UserPromptExpansion/ExitPlanMode/ReportFindings or Stop.background_tasks. update_plan is not proof of plan exit. SubagentStart context is advisory, not a dispatch veto.

### Rule disposition (original row numbers)

| # | Existing policy | Codex scope and release condition |
|---|---|---|
| 1 | Ask main thread to delegate code edit | Deferred until native hook-initiated approval is supported. Retain written guidance and Claude ASK behavior. Row 2 remains independent and can deny missing reads. |
| 2 | Read CODE_STYLE.md, CLEAN_ARCHITECTURE.md and applicable language guide before code edit | Conditional deny on observed edits with trustworthy successful-read attribution. No session-wide sharing across agents. |
| 3 | Read SKILL_AUTHORING.md before editing SKILL.md or skills/<name>/** | Same prerequisites as row 2, independent of whether target is code. |
| 4 | Read references/implementation.md before coding-capable dispatch | Conditional deny on spawn_agent. Validate arguments, caller identity and agent profile mapping. Do not reuse Claude's read-only profile list; unknown profiles are not established read-only. |
| 5 | Read CLEAN_CODE.md and CLEAN_ARCHITECTURE.md before any skill whose last name segment contains "review", case-insensitively | Defer unless an observable, attributable pre-invocation event exists. A successful read of a review SKILL.md is not necessarily invocation. Keep AGENTS.md guidance. |
| 6 | Architectural reduction review before plan exit | Defer absent an actual exit event. Do not gate update_plan or every Stop; keep written guidance. |
| 7 | Deny javap command segment | Direct reuse for supported Bash path, subject to one integration smoke. |
| 8 | Ask about newly staged scripts that no test matches or names | Deferred until native hook-initiated approval is supported. Keep the shared staged-file classifier and Claude ASK behavior; no Codex Git-index lookup for this rule. |
| 9 | Review report heading, block once | Reuse exact heading check and Stop serializer; defer shipping until review activation and report completion can be attributed. Only ship a narrower synchronous-review variant with explicit owner acceptance and evidence. |
| 10 | Prompt read of WRITING.md at startup and after compaction | The standalone 0.4.2 portable manifest registers the existing hook. Discovery, trust and delivery were verified on Codex 0.175.0. |
| 11 | Relative link/anchor test | Reuse unchanged. |

### What not to hook

Don't try these. Each needs judgment about intent or quality, or belongs elsewhere.

- **Judgment:** no sycophancy, learning from clarification, document sync checkpoints, design review judgment, transitive removal, prose quality, the delegation-cost guidance, and TDD red-first (a hook can't see why a test failed).
- **Agent roles:** test writer, implementer and fixer being distinct. A hook could stop one agent from editing both tests and production code, but nothing says which agent holds which role. Deferred.
- **Style rules** (120 columns, nesting, braces, named functions, Given/When/Then names, no sleeps): each project's linter owns these. `CODE_STYLE.md` says to follow a codebase's own lint config, and a hook would override it.
- **Merge-request review without per-file API calls:** the tools also serve non-review uses.
- **Jira CLI over MCP:** "prefer" isn't "always", and the CLI covers only part of the MCP surface. Skipped.

## Architecture

Keep one implementation of policy. Introduce only the small Codex-specific parts actually required by Step 0B. Prefer hooks/codex/ for event normalization and registration, keeping existing Claude entry points intact; the exact directory is a proposed choice, not an owner decision.

- Reuse gate_rules.py (extension and suffix predicates), shell_commands.py (existing grammar and known limitations), and read_gate.py's guide selection and denial decisions. Split event decoding from policy only where required; do not copy rule tables. Shared helper names can remain unchanged if they accept normalized inputs.
- Reuse hook_io.py's JSON stdin reader, fail-open runner, warning shape, deny serializer and Stop serializer. Keep shared ASK unchanged; the Codex adapter treats ASK as no decision and never emits permissionDecision ask. Where practical, skip evaluation of deferred ask-only checks, including staged-file lookup. A valid no-op is empty stdout with exit 0; preserve normal approval flow. Keep synchronous handlers and short explicit timeouts (existing 10 seconds is an initial bound, not a measured optimal value).
- Preserve append-only JSONL storage and path-suffix lookup. Use isolated Codex ledger namespace and an explicit normalized agent key. Do not carry Claude's fork inheritance into Codex without verified semantics. Never grant one agent credit for another agent's reads. A null or unknown identity is not main by default. Avoid false denials on paths where guide availability cannot be established; leave the rule unregistered if evidence is insufficient.
- For apply_patch, enumerate all affected paths from the patch grammar, including additions, updates, deletions and move source/destination as applicable. Validate grammar against the pinned Codex source. Treat paths as structured input, not arbitrary lines of patch content. Apply the union of applicable requirements. Missing-guide denials remain effective independently of the deferred delegation gate. Keep mixed code/doc and code/skill patches covered. Do not attempt general shell-write interception.
- For successful reads, normalize only supported read operations proven to deliver guide content to that caller. Use narrow deterministic shell read forms (for example direct cat of a guide) and actual read MCP tools if used. Verify completion, status, response and truncation behavior; do not count command intent, grep, failed reads or arbitrary partial reads. Multi-file and paginated output need evidence before counting; otherwise leave unsupported. The existing Claude gate is already a read proxy, not proof of full context. Respect the written allowance for already-present content; note if hook-observable reads cannot cover it rather than force an endless reread cycle. Avoid broad shell parsing projects and transcript inference.
- For spawn_agent, normalize its actual arguments and verified coding-capable profile mapping; keep the guide prerequisite separate from agent role logic. If tool identity cannot be attributed, defer row 4 as well as rows 1–3.
- Keep review heading checking independent of lifecycle recording. Current main assumes Claude background_tasks and agentId; these are not established Codex inputs. If a supported invocation and agent lifecycle correlation exists, track active review IDs and completion/report delivery separately; SubagentStop alone is not proof the parent has presented the report. Close exactly the review being checked before requesting one continuation. No blanket Stop enforcement. Preserve standards-review exemption for heading only, not row 5. Treat missing final text as unknown if report delivery is not established.
- Keep row 7 and row 8 shell policy shared, but enable only row 7 for Codex. Do not invoke the staged lookup solely to evaluate the deferred row 8. Existing shell parser gaps include nested shell/command substitution and option wrappers; existing git stage lookup does not model same-command add/commit, changed working directories or git -C effects. Do not silently expand scope. Existing staged lookup returns [] on git failure, so distinguish that failure from a verified empty index if surfacing a warning; this is optional shared hardening, not a prerequisite to row 7.

## Step 0B — minimal runtime and source verification

### B0. No model calls

Record installed `codex --version` and supported client(s). Read version-matched open-source hook schemas and implementation/tests for tool names and arguments, agent fields, shell result status, workdir, skill and plan paths, Stop semantics, and error/timeout behavior. Main-branch schemas may lead released behavior; do not treat them as proof. If a capability is absent from the pinned version and cannot be implemented reliably, mark its row deferred before any model run.

Use a disposable CODEX_HOME and scratch repo. Install marketplace packages, inspect /hooks in CLI, review/trust exact definitions, verify root paths and absence of duplicate registration without invoking a model where the installed version permits. Do not use the owner's production configuration. Keep probe files private/local; capture only minimal structured field shapes and synthetic fixture data, not real prompts, full transcripts or secrets. Never ship a logging hook.

### B1. One combined discovery session (target)

Use a low-cost supported model and low reasoning effort, synthetic guide and source files, no external tools/network, one short subagent. A logging-only configuration observes startup, a direct successful guide read, missing-file read, apply_patch, a harmless Bash call, a compound javap test using a harmless dummy executable, spawn_agent, equivalent child read/edit and completion, parent wait/report, Stop. Capture before/after event fields, correlation, tool result shapes, actual command workdir, and whether hooks fire in child. If useful and available, include one synthetic skill use; log explicit/implicit distinction if observable. Stop if the requisite data is absent. Do not fabricate identity or broaden transcript access to make a rule appear supported.

### B2. One interactive session (target; only if required)

Reuse a scratch session to verify startup and a manual /compact reinjection, explicit skill selection if B1/source left it open, plan transition only if source review identifies a plausible hook. No permission-request probe or test of unsupported ask is needed for deferred rows 1 and 8; no artificially huge context to force auto compaction. Verify written guide path is installed and reachable. Test continued turn behavior only for a supported review route. Use a synthetic continuation hook if necessary and cap it to one request. Check a later unrelated turn is not affected. Do not assert writing quality from this test.

### Evidence and fallback

Store version, event schema excerpts, fixture names, observations and supported row decisions. If agent identity cannot distinguish parent/child on both pre/post, do not ship a shared-session read gate or guess that all calls are main. Main-only enforcement is acceptable only if main events can actually be distinguished. If the read evidence is too weak, defer rows 2–4; if skill activation/report correlation is absent, defer rows 5/9. If no plan-exit event, omit row 6. Subagent start may provide advisory context but is not equivalent to the hard dispatch/read gate; owner approval needed for such a downgrade.

## Steps 1–8 — implementation after Step 0B

1. Pin current main, run unchanged test baseline; preserve the Claude build and the latest review-heading behavior. Select only supported rows; add Codex registration via explicit portable-manifest hook path.
2. Separate test-writing agent adds Codex fixture tests before implementation. Use documentation examples as schema fixtures, and sanitize actual B1/B2 events as captured fixtures. Retain all existing tests. Cover deny/no-op mapping, suppression of shared ASK without changing Claude behavior, and absence of staged lookup for deferred row 8; malformed input and timeout behavior; multi-path patch; language/skill union; wrong/failed/partial read; cross-agent isolation and missing identity; known read-only vs unknown profiles; successful completion vs transport; review-once/heading/no unrelated turn for enabled routes; shell positives/negatives; configuration and trust assumptions. Test only supported features; deferred behavior should be absent or explicitly documented, not fake successful fixtures.
3. Separate implementer writes minimal adapter and packaging. No change to tests merely to make them pass.
4. Separate fixer and read-only reviewer examine the diff against the original rules and observed evidence; verify no Claude regression, no silent policy changes, no unsupported output, no duplication. Report coverage and limitations.
5. Run Python 3.9-compatible unittest suite, links test, links fixture test and install test. Preserve existing suite and test names. Run adapter scripts directly with JSON stdin and local temp Git fixture repositories, including the existing Claude staged-file lookup regression tests. Codex must not perform that lookup for deferred row 8. No Codex credits needed.
6. Document Codex installation/trust, supported and deferred rows, the lack of hook-initiated approval, paths/coverage gaps and troubleshooting. No manual registration unless automatic discovery fails on the pinned version. No changes to shared guidance without owner approval.
7. Writing plugin: register the existing `SessionStart` hook in its portable manifest. Keep the same reminder command and conditional reread policy. Measure actual instruction token cost if a tokenizer or usage evidence is available. Account for reading the full guide separately.
8. Do not install into owner configuration until approved. Keep local marketplace distribution distinct from public directory submission.

## Verification and cost control

PR #7 reports 207 Python unit tests passing on 3.9.6 and 3.14, 14 links checked, 17 link-checker fixture tests and 30 install tests. Its initial 24-session Claude eval cost $1.51. These are historical results, not rerun here. Do not reproduce the six-case A/B evaluation suite on Codex by default.

Target future paid-model work: one combined discovery session, one interactive session if necessary, one combined release smoke after adapter tests pass (roughly 2–3 sessions, not guaranteed; manual compaction or subagent may add model requests). Cap tool/model turns, subagents and output per probe, use low-effort supported model, log usage, and stop at missing prerequisite. Prefer source inspection and deterministic tests first. Escalate only for a reproducible unresolved failure. No quality benchmark or full autonomous implementation experiment is needed for hook plumbing.

Release smoke: verify trusted installed plugin starts; for supported rows, demonstrate denied attempt, guide read and successful retry; demonstrate Bash javap refusal and unaffected grep; verify Markdown edit is unaffected; demonstrate malformed input allows call with warning. Do not run model-backed approval tests for deferred rows 1 and 8. If review tracking ships, check one missing heading continuation followed by corrected reply and unrelated turn; otherwise skip it. Reuse B2 for writing hook startup/compaction evidence if configuration unchanged. Test timeout/kill in a local subprocess and one runtime failure only if needed; Python exception handling cannot catch process startup failures or external termination. Do not require live model runs to test deterministic branch permutations.

## Owner decisions (before affected implementation)

- Resolved for this revision: defer rows 1 and 8 in Codex, retain written guidance and shared ASK. No approval emulation or extra runtime tests; revisit after documented native support.
- Deferred rows 2–4 until Codex supplies sufficient read and caller evidence.
- Used separate Codex registration in this repo and preserved the Claude `hooks/hooks.json` registration.
- Deferred row 9. A synchronous review variant requires an attributable review event and explicit acceptance of its reduced coverage.

## Status

Harness Gate 0.1.6 packages the verified Bash hook. The Engineering Writing 0.4.2 manifest change is prepared in its standalone repository. Installation into the owner's configuration requires separate authorization.

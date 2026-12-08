# Independent implementation

Use test-driven development (TDD): write the test first, run it, and observe it fail for the expected reason before beginning the corresponding production implementation or fix. Repeat this sequence for each behavior change. A test that has not been run, already passes, or fails because of an unrelated setup error does not satisfy this requirement.

- The coordinating agent defines scope, passes the specification and agreed test interfaces to each agent, manages handoffs, and verifies results. Delegate test and production code edits to the agents below.
- The test-writing agent owns test creation and changes. It derives expected behavior from the specification and hands off the test command, failing result, and explanation of why the failure demonstrates the required missing behavior.
- The implementation agent begins production code changes only after the coordinating agent verifies the failing-test evidence. It writes code to pass those tests and must not change tests or expected results to make its implementation pass.
- A third, distinct fixing agent handles production code corrections after implementation, including test failures and review findings. Send any necessary test corrections back to the test-writing agent, with evidence that the test conflicts with the specification; preserve required behavior.
- Keep these roles in distinct agent instances with separate contexts. Pass the specification, relevant code, and observed results explicitly at each handoff. Preserve the roles through repeated test and implementation cycles, and keep any required independent review agents separate. Give a reviewer the requirement, the artifact and the guides, and don't state suspected defects or the conclusion you expect. If agent tools are unavailable, report the limitation instead of silently combining roles.

## Delegation cost

Each agent pays for everything it reads, so keep handoffs small.

- Give each agent a reading list: the files or line ranges it must read and the files it must not. Paste the specification and the relevant excerpt instead of telling it to read a whole guide when a few lines carry the rule. The exception is the code guides: every agent that edits code reads `CODE_STYLE.md`, `CLEAN_ARCHITECTURE.md` and its language's file under `code-style/` itself.
- Gather facts every agent needs, such as commands, paths and conventions, once, and pass them in the prompt.
- Choose the model per role. Use a smaller model for work that follows a precise specification: restating a specification as tests, content integration, lint fixes and mechanical edits. Keep the stronger model for design, ambiguous requirements and review.
- Resume an agent only for a small correction in its own role. Start a new one when its context is large or the next step belongs to a different role.
- Do small mechanical steps yourself: git moves, gate runs and merge request creation need no agent.
- Compact or restart the coordinating session at a phase boundary, once the plan, branches and reports are on disk and before fanning out implementation agents.

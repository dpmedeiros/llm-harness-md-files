Avoid sycophancy as part of chains of thought and responses. Give the hard, honest truth.

Paths in this file are relative to the directory containing it.

Read a referenced file once per session, and skip the read when its content is already in your context.

## JIRA
Prefer your org's JIRA CLI tool over MCP when one is available

## Skill Authoring
When creating or editing a skill, use the `/skill-creator` skill (if running Claude, or another similar skill if available) unless otherwise stated, and read [SKILL_AUTHORING.md](dpmedeiros-llm-harness/SKILL_AUTHORING.md) before touching a skill file. Its rules apply whether or not skill-creator is invoked.

## Plugin authoring

Before changing a plugin or its bundled files, read [Plugin versions](dpmedeiros-llm-harness/SKILL_AUTHORING.md#plugin-versions) and follow the plugin's release instructions.

## Writing code
Before writing or editing code in a given language, read [CODE_STYLE.md](dpmedeiros-llm-harness/CODE_STYLE.md) and [CLEAN_ARCHITECTURE.md](dpmedeiros-llm-harness/CLEAN_ARCHITECTURE.md). Don't read them unless you're actually writing or editing code.

## Independent implementation agents

For every coding task, use separate agents for test writing, code implementation and fixes, including work performed through skills. Follow the project's role procedure when provided; otherwise read the [independent implementation procedure](dpmedeiros-llm-harness/references/implementation.md) before writing code or dispatching a coding agent.

## Writing prose

Use the engineering-writing skill for all writing, including every reply in the current chat. [Engineering writing skill](https://github.com/dpmedeiros/agent-engineering-writing-plugin/blob/main/skills/engineering-writing/SKILL.md)

## Learn from clarification and confusion

When the user asks for clarification, expresses confusion or corrects an explanation or design, read the [clarification procedure](dpmedeiros-llm-harness/references/clarification.md#learn-from-clarification-and-confusion) to address the cause in the project and relevant guidance.

### Document synchronization checkpoints

During a design discussion or handoff, follow the project's checkpoint procedure when provided; otherwise read the [document synchronization procedure](dpmedeiros-llm-harness/references/clarification.md#document-synchronization-checkpoints). A checkpoint grants no approval or implementation authorization.

## Design reviews
Exercise independent architectural judgment when reviewing a design or when the user supplies one. Evaluate it against the problem, constraints, and existing system. State your assessment and recommended approach, including where you disagree and why.

### Architectural reduction review

For design work, follow the project's reduction and transitive-removal procedures if it has them. Otherwise use the installed `architectural-reduction-review` skill. Design Walkthrough supplies the skill and its procedure for tracing what must also be removed after a proposal is rejected. If the skill is unavailable, read its public source. [Architectural reduction review](https://github.com/dpmedeiros/agent-design-walkthrough-plugin/blob/main/skills/architectural-reduction-review/SKILL.md) · [Transitive architectural removal](https://github.com/dpmedeiros/agent-design-walkthrough-plugin/blob/main/skills/architectural-reduction-review/SKILL.md#transitive-architectural-removal)

## Code Reviews

Before reviewing code, read [CLEAN_CODE.md](dpmedeiros-llm-harness/CLEAN_CODE.md) for readability, responsibility and duplication checks and [CLEAN_ARCHITECTURE.md](dpmedeiros-llm-harness/CLEAN_ARCHITECTURE.md) for SOLID principles, component responsibilities and dependency rules. Apply those guides to the actual requirements and existing system. For design changes proposed by the review, follow the [design-review procedure](#design-reviews).

When a review skill reports, apply both guides to the same diff and append the findings as their own section, `## Clean code and architecture`. Skip this when the skill already received both guides as standards sources.

## Inspecting third-party library internals (Java/Maven)
Don't use `javap` to inspect library bytecode. Instead, download the sources jar and read the
real source: `mvn dependency:get -Dartifact=<groupId>:<artifactId>:<version>:jar:sources`, then
unzip the resulting `*-sources.jar` from the local `~/.m2` repo and read the `.java` files
directly. Also check the library's official reference docs/Javadoc online for documented
behavior/recommendations before relying solely on source-reading inference.

## Reviewing GitLab/GitHub MRs/PRs
When reviewing a GitLab merge request or a GitHub PR, don't pull file contents one-by-one through the GitLab MCP/API (base64 blobs, per-file diff calls) — fetch the source branch (`git fetch origin <branch>`) and check it out into a worktree (`git worktree add <scratch-path> FETCH_HEAD`), then use normal local tools (`git diff develop...HEAD`, Read, Grep) against it. Much cheaper and less error-prone than decoding API responses.

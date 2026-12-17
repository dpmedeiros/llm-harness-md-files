Identify disagreements and explain the evidence for them.

Paths in this file are relative to the directory containing it.

Read a referenced file once per session, and skip the read when its content is already in your context.

## JIRA
Prefer your org's JIRA CLI tool over MCP when one is available

## Skill Authoring
When creating or editing a skill, use the `/skill-creator` skill (if running Claude, or another similar skill if available) unless otherwise stated, and read [SKILL_AUTHORING.md](dpmedeiros-llm-harness/SKILL_AUTHORING.md) before touching a skill file. Its rules apply whether or not skill-creator is invoked.

Before editing any agent instruction file, including a skill, agent definition, hook-injected text, `AGENTS.md`, `CLAUDE.md` or a guide they load as rules, read [Review instruction changes](dpmedeiros-llm-harness/SKILL_AUTHORING.md#review-instruction-changes) and [One authoritative home per rule](dpmedeiros-llm-harness/SKILL_AUTHORING.md#one-authoritative-home-per-rule), and apply them before handoff.

## Plugin authoring

Before changing a plugin or its bundled files, read [Plugin versions](dpmedeiros-llm-harness/SKILL_AUTHORING.md#plugin-versions) and follow the plugin's release instructions.

## Writing code
For code edits, read the [code style guide](dpmedeiros-llm-harness/CODE_STYLE.md) and its applicable language guidance. Preserve ownership, dependency direction, portability and testability. Introduce an abstraction when a real dependency or required variation justifies it. For changes to component responsibilities or interfaces, apply the [architecture standard](dpmedeiros-llm-harness/CLEAN_ARCHITECTURE.md).

## Writing prose

Use the engineering-writing skill for all writing, including every reply in the current chat. [Engineering writing skill](https://github.com/dpmedeiros/agent-engineering-writing-plugin/blob/main/skills/engineering-writing/SKILL.md)

## Learn from clarification and confusion

When the user asks for clarification, expresses confusion, corrects an explanation or design, or requests a handoff outside a walkthrough, read the [clarification and synchronization procedure](dpmedeiros-llm-harness/references/clarification.md).

## Select review sources

Before excluding a candidate source or catalog entry from a review set, read its content: at least its entry point and headings. Record the reason for each exclusion in the review input or report.

## Design reviews
At the design review transition, apply the project’s required critique and architectural reduction criteria before seeking approval. Exercise independent architectural judgment when the user supplies a design. Evaluate it against the problem, constraints, and existing system. State your assessment and recommended approach, including where you disagree and why.

## Code review standards

For every code review, apply the standards in `harness-gate:code-review`, including when another skill conducts the review.

For a human-facing review report, use Engineering Writing’s report layout and attribute findings to their reviewer. When a review runs as an independent gate, the reviewer returns the verdict its review procedure requires to the agent that requested it, instead of a human-facing report.

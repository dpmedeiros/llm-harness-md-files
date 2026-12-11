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

For every coding task, including work performed through skills, use separate agents for test writing, initial implementation and fixes. Follow the independent-implementation skill.

## Writing prose

Use the engineering-writing skill for all writing, including every reply in the current chat. [Engineering writing skill](https://github.com/dpmedeiros/agent-engineering-writing-plugin/blob/main/skills/engineering-writing/SKILL.md)

## Learn from clarification and confusion

When the user asks for clarification, expresses confusion, corrects an explanation or design, or requests a handoff outside a walkthrough, read the [clarification and synchronization procedure](dpmedeiros-llm-harness/references/clarification.md).

## Design reviews
Exercise independent architectural judgment when reviewing a design or when the user supplies one. Evaluate it against the problem, constraints, and existing system. State your assessment and recommended approach, including where you disagree and why.

## Code review standards

For every code review, apply the standards in `harness-gate:code-review`, including when another skill conducts the review.

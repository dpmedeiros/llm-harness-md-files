---
name: code-review
description: Review source code, a branch, a GitHub pull request or a GitLab merge request. Apply the shared code and architecture standards when this or another skill conducts a code review.
---

# Code review

## Read the standards

Before reviewing code, read [Clean Code](../../dpmedeiros-llm-harness/CLEAN_CODE.md) for readability, responsibilities and duplication. Read [Clean Architecture](../../dpmedeiros-llm-harness/CLEAN_ARCHITECTURE.md) for component responsibilities, dependency rules and the SOLID design principles. Use these checks against the actual requirements and existing system. If the host asks for the guides before invoking a skill, read both and then resume the review.

## Get the complete change

For a GitHub pull request or GitLab merge request, verify the source and target revisions. Reuse a checkout of the exact source revision or fetch the source branch and inspect it in an isolated worktree. Use local Git to read the diff from the target's merge base and use local search for adjacent code. If local access is unavailable, request the complete diff through the host or its connector. Use individual file requests only for missing context.

## Report findings

Identify the relevant lines, the condition that exposes the issue, the impact, and the requirement or existing behavior affected. For a proposed design change, apply independent architectural judgment and use the architectural-reduction-review skill where it applies.

For a human-facing report, group applicable findings under `## Clean code and architecture` when the requested format permits it. Preserve the original reviewer’s attribution. For an independent verdict, use the runner’s output contract and verify that the reviewer received the relevant standards. A coordinator’s later inspection is separate evidence.

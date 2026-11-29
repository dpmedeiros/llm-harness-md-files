---
name: architectural-reduction-review
description: Use when proposing, drafting, substantively revising or reviewing an engineering design, or when a proposed mechanism, abstraction, data structure or requirement is rejected. Find the smallest design that meets current requirements.
---

# Architectural reduction review

Start with the existing system and find the smallest design that meets the current requirements. Follow the project's own reduction and transitive-removal procedures where it defines them.

## Review the design

Review during drafting, before presenting a design for approval or handing it to implementation, and when evaluating a supplied design. Recheck affected conclusions after substantive changes.

When delegation is available, use a read-only reviewer independent of the design author. Give them the current requirements, relevant implementation and design, and the proposal. Otherwise perform the review yourself and report that independent review was unavailable.

- Check whether the existing system can meet the requirements without a new mechanism.
- Challenge every proposed component, abstraction, state store and execution path. Keep an addition only when a current requirement or demonstrated constraint justifies it and the evidence shows why reuse or a smaller change falls short. Check who owns it and how it must behave on failure.
- Remove, merge, simplify or defer unjustified additions. Defer additions justified only by speculative future needs.
- State the smallest sufficient approach and its tradeoffs. When the evidence supports it, conclude "No new mechanism is needed." The work may still require a direct change to existing code, configuration, documentation or tests.

## Record and reconcile the findings

Record the verdict, the requirements and evidence behind it, and any unresolved findings in the work record. Apply [transitive architectural removal](#transitive-architectural-removal) to rejected proposals. Before approval or implementation handoff, reconcile the owning requirements, design and implementation plan at the project's document synchronization checkpoint when one is defined. Preserve required behavior and bring proposed requirement changes to the user. The reviewer recommends a design. The user decides whether to approve it.

Investigate unresolved design decisions before asking the user. Use `/mattpocock-skills:grill-me` when available. Resolve prerequisite decisions first, then ask the user to decide each remaining question with a recommendation and rationale. Wait for the user's answers and confirmation of shared understanding before implementing the design.

## Transitive architectural removal

When a proposed mechanism, abstraction, data structure or requirement is rejected, trace its direct and indirect dependents.

- Remove each dependent unless a current requirement in the remaining scope independently justifies it. For each one you keep, cite that requirement and explain the dependent's remaining purpose. Repeat through the dependency chain until every retained element has a reason to exist.
- Reevaluate affected interfaces, workflows, error cases and acceptance criteria. Update requirements, design documents, schemas, examples and implementation specifications to describe the remaining architecture. Delete definitions and references to rejected concepts from documents that govern current work. Keep historical decisions in review records only when they still help the reader.
- Verify that retained requirements, interfaces, ownership and workflows agree, and that affected acceptance criteria still check the required behavior. Look for assumptions that depend on the rejected proposal as well as names and links. Finish when you have removed every unsupported dependency and stale reference from the documents that govern current work.

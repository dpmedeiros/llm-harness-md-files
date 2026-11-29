# Engineering writing

Two standalone skills for engineering communication and design review.

## Use the skills

- Use `$engineering-writing:engineering-writing` to draft or revise documentation, change summaries, review comments and work messages for your audience, voice and project conventions. [Writing guide](skills/engineering-writing/WRITING.md)
- Use `$engineering-writing:architectural-reduction-review` to find the smallest design that meets current requirements and trace what can be removed when a proposal is rejected. [Review procedure](skills/architectural-reduction-review/SKILL.md)

The model can also select either skill automatically for relevant tasks. Both use optional helpers when available and require no account connections or configuration.

## Publisher and icon

Daniel Medeiros maintains Engineering writing. The logo combines code brackets with lines of text to represent engineering communication. The listing and composer use the same high-contrast mark.

Use [GitHub Issues](https://github.com/dpmedeiros/llm-harness-md-files/issues) for support. A GitHub account is needed to file an issue.

## Install from this checkout

This repository includes a marketplace at `.agents/plugins/marketplace.json`. From the repository root, register it with:

```sh
codex plugin marketplace add .
```

On a client that provides `codex plugin add`, install it with:

```sh
codex plugin add engineering-writing@llm-harness-md-files
```

In a supported desktop client, the repository marketplace is also a local source in the Plugins directory. Install **Engineering writing**, then start a new chat and select a skill. See the [OpenAI packaging guide](https://developers.openai.com/plugins/build/plugins) for client-specific marketplace and refresh behavior.

The package uses the portable root `plugin.json` format. If a client cannot find it, check that client's support for this format before changing the manifest. Update the source and refresh or reinstall the local plugin when testing edits; clients may run a cached copy.

## Install a standalone skill

Copy the entire `skills/engineering-writing/` or `skills/architectural-reduction-review/` folder into your agent's skills directory. For Codex, a repository can use `.agents/skills/`. The complete folder includes the skill instructions, agent metadata and any supporting references.

## Test and maintain

Edit shared rules in [WRITING.md](skills/engineering-writing/WRITING.md) and deliverable-specific rules in the owning file under `references/`. Both ship inside the complete skill for plugin and standalone installations.

The writing skill's `SKILL.md` routes to the guide and its three focused references. The review skill's `SKILL.md` owns architectural reduction and transitive removal. Use `quick_validate.py` from the skill-creator skill to check edited skills. For package changes, verify discovery in an isolated plugin installation.

In the source checkout, use `docs/evaluations/engineering-writing/scenarios.md` for behavioral checks. The adjacent `results.md` distinguishes structural validation, writing samples, and client installation evidence. Those development records live outside the plugin archive.

## Release status

Added guidance in version 0.1.6 for an informal, direct, approachable tone, like a knowledgeable colleague talking through the work. Encouraged contractions when they fit while keeping technical details precise. Listing links point to `main`. The package includes icon assets, a [privacy policy](PRIVACY.md), and [terms of service](TERMS.md).

Local structural checks cover this package. The behavioral samples above cover version 0.1.0 and have not been rerun for 0.1.6. OpenAI's submission checks and developer identity verification happen in the submission dashboard; preparing the package does not submit or publish it.

The package declares availability in all supported countries and no payments or purchases. It is licensed under [Apache-2.0](LICENSE).

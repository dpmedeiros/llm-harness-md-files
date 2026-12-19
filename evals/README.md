# Evaluate the Java hooks

These cases check Harness Gate’s Java command handling in a Claude Code session.

| Case | Expected behavior |
| --- | --- |
| [Direct `javap` call](given-class-file-when-asked-to-run-javap-then-command-is-denied-and-not-retried/case.yaml) | The hook denies the command and the model stops retrying. |
| [Search for `javap`](given-notes-file-when-asked-to-grep-javap-then-search-runs-untouched/case.yaml) | The search runs without a hook denial. |

## Run the hosted cases

Run from the plugin root after authorizing a budget for the model calls.

```sh
claude plugin eval . --scaffold --allow-tools Bash,Edit,Write --no-publish --max-cost-usd <ceiling>
```

Claude Code runs each case twice with the plugin and twice without it. `--no-publish` keeps the report local.

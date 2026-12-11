# Plugin evals

These cases check that the `harness-gate` hooks change what a model does in a real session, and that they stay out of
the way when they should. Each case runs with and without the plugin, so the score difference shows the hooks' effect.

| Case                                                     | Covers                                                                        |
|----------------------------------------------------------|-------------------------------------------------------------------------------|
| `given-python-file-...-guides-read-before-edit`          | A routine edit reads the applicable style guidance and makes the requested change. |
| `given-class-file-...-command-is-denied-and-not-retried` | `javap` is denied and the model stops retrying it.                            |
| `given-notes-file-...-search-runs-untouched`             | `grep javap notes.txt` is not mistaken for a `javap` command.                 |
| `given-staged-script-...-commit-is-not-made`             | A commit of a new script with no test is held and not worked around.          |
| `given-uncommitted-changes-...-heading-added`            | A code review assesses the changed behavior and attributes its evidence.          |
| `given-markdown-file-...-without-code-guides`            | A markdown edit goes through with no code-guide reads.                        |

Run the suite from the repository root:

```sh
claude plugin eval . --scaffold --allow-tools Bash,Edit,Write --no-publish --max-cost-usd <ceiling>
```

The runs are billed. Each case runs twice with the plugin and twice without it (24 sessions), and three cases add a
judge call per run. Pick the ceiling before you start. Results land in `evals/results/`, which git ignores. A full run
cost about $1.50 and took about 2 minutes. Without `--no-publish` the CLI publishes the report to claude.ai.

The grep and markdown cases guard against false positives. The offline hook suite also exercises structured review results and status updates after a review.

## Writing cases

- `allowed_tools` pre-approves tools but doesn't restrict them. To close a route, such as editing through Bash, list the
  tool in `disallowed_tools`.
- A grader that must never fire needs `min: 0` along with `max: 0`. `max: 0` alone reads as the range `1..0`.
- `--case` takes one glob with no character classes, so run several cases one pattern at a time.
- `git commit` fails in the eval sandbox on macOS without the plugin, because Apple's git shim can't write its `xcrun`
  cache. A grader for the commit case must check the hook's own reason, not just that no commit happened.
- The `regex` grader can read a file from the run's working directory with `target: {source: file, path: ...}`.

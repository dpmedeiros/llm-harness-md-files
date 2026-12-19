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
| `given-skill-change-...-behavior-eval`                   | A skill change plan includes an eval for the decision it changes and a nearby case. |

## Check whether a test detects a defect

Run this offline check before changing test-writing guidance. Give a trusted, self-contained Python `unittest` file the task of testing `deadline.is_due(today, deadline)` with dates. The function must return true on and after the deadline. The grader runs the same suite against the correct comparison and a seeded version that misses the deadline day.

```sh
python3 tools/grade_deadline_tests.py /absolute/path/to/test_deadline.py
python3 -IB -m unittest discover -s tests -p behavioral_grader_test.py
```

A qualifying suite passes the reference version and detects the defect by assertion. The repository fixtures include a concise boundary test and a labelled test that misses the defect. Record both outcomes with the candidate revision.

## Check a prompt or model upgrade

Start with the offline regressions and both clients’ installed component inventories. Check the role receiving each instruction, a request that should select it, a nearby request that should select another workflow, and a held-out request phrased differently. Preserve the expected decision, permitted writes and verification evidence. For an authorized model comparison, change the prompt or model separately and record the effective model, effort, task outcome, rework, time and tokens.

## Run the hosted cases

Run the suite from the repository root:

```sh
claude plugin eval . --scaffold --allow-tools Bash,Edit,Write --no-publish --max-cost-usd <ceiling>
```

The runs are billed. Each case runs twice with the plugin and twice without it. Cases with an LLM grader add a
judge call per run. Pick the ceiling before you start. Results land in `evals/results/`, which git ignores. Without `--no-publish` the CLI publishes the report to claude.ai.

The grep and markdown cases guard against false positives. The offline hook suite also exercises structured review results and status updates after a review.

## Writing cases

- `allowed_tools` pre-approves tools but doesn't restrict them. To close a route, such as editing through Bash, list the
  tool in `disallowed_tools`.
- A grader that must never fire needs `min: 0` along with `max: 0`. `max: 0` alone reads as the range `1..0`.
- `--case` takes one glob with no character classes, so run several cases one pattern at a time.
- `git commit` fails in the eval sandbox on macOS without the plugin, because Apple's git shim can't write its `xcrun`
  cache. A grader for the commit case must check the hook's own reason, not just that no commit happened.
- The `regex` grader can read a file from the run's working directory with `target: {source: file, path: ...}`.

#!/usr/bin/env python3
"""Shell guard: a PreToolUse hook for Bash calls (rules 7 and 8).

- Rule 7: a segment whose command word is `javap` is denied. Read the library's sources jar instead.
- Rule 8: a `git commit` whose staged files include a newly added script and no test file asks for confirmation.

Every gate is a proxy: it proves a command matched, not that the command was understood. The checks are discipline
aids, not security controls, so any internal error allows the call and prints a visible warning. The guard keeps no
ledger and needs no guides directory. The one side effect is the `git diff --cached` lookup in `staged_files`.

Known gaps, not handled: `bash -c "javap X"`, `$(javap X)` and edits made through Bash.
"""
import functools
import os
import subprocess
import sys

# Python leaves this script's directory off sys.path under PYTHONSAFEPATH=1 or -P, and the shared modules live in it.
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))

from gate_rules import is_code_file  # noqa: E402
from hook_io import ASK, DENY, Decision, pre_tool_use_output, run_hook  # noqa: E402
from shell_commands import bash_segments  # noqa: E402

JAVAP_COMMAND = "javap"
GIT_COMMAND = "git"
GIT_COMMIT = "commit"
GIT_OPTIONS_WITH_VALUE = frozenset(["-C", "-c"])
GIT_TIMEOUT_SECONDS = 5
ADDED_STATUS = "A"
STAGED_TEST_STATUSES = frozenset(["A", "M"])
TEST_DIRECTORIES = frozenset(["test", "tests"])
TEST_NAME_PREFIX = "test_"
TEST_STEM_SUFFIXES = ("_test", ".test", ".spec", "Test", "Tests")

JAVAP_REASON = (
    "javap is not allowed. Download the sources jar for the library (mvn dependency:get "
    "-Dartifact=<groupId>:<artifactId>:<version>:jar:sources), unzip it from the local repository and read the "
    ".java files instead."
)
COMMIT_REASON = "This commit adds a new script but stages no test file. Confirm the missing test is intended."


def git_subcommand(segment):
    """The git subcommand of a segment, after any `-C <dir>` and `-c <key=value>` options, or None."""
    rest = segment[1:]
    while rest and rest[0] in GIT_OPTIONS_WITH_VALUE:
        rest = rest[2:]
    return rest[0] if rest else None


def is_git_commit(segment):
    return segment[0] == GIT_COMMAND and git_subcommand(segment) == GIT_COMMIT


def is_test_name(name):
    stem = os.path.splitext(name)[0]
    return name.startswith(TEST_NAME_PREFIX) or stem.endswith(TEST_STEM_SUFFIXES)


def is_test_file(path):
    directory, name = os.path.split(path)
    in_test_directory = any(part in TEST_DIRECTORIES for part in directory.split("/"))
    return in_test_directory or is_test_name(name)


def is_script(path):
    return is_code_file(path) and not is_test_file(path)


def decide_commit(staged):
    """Rule 8: a staged new script with no staged test file asks for confirmation."""
    added_scripts = [path for status, path in staged if status == ADDED_STATUS and is_script(path)]
    has_staged_test = any(status in STAGED_TEST_STATUSES and is_test_file(path) for status, path in staged)
    if not added_scripts or has_staged_test:
        return None
    return Decision(ASK, COMMIT_REASON + " New scripts: " + ", ".join(added_scripts))


def decide_javap(segments):
    """Rule 7: deny a segment that runs `javap`."""
    if any(segment[0] == JAVAP_COMMAND for segment in segments):
        return Decision(DENY, JAVAP_REASON)
    return None


def decide_shell_guard(event, staged_lookup):
    """Rules 7 and 8. The staged files are looked up only when a `git commit` segment is present."""
    segments = bash_segments((event.get("tool_input") or {}).get("command") or "")
    javap_decision = decide_javap(segments)
    if javap_decision is not None:
        return javap_decision
    if any(is_git_commit(segment) for segment in segments):
        return decide_commit(staged_lookup())
    return None


def parse_name_status(output):
    """(status, path) tuples from `git diff --cached --name-status`. A rename `R100 old new` is ("R", "new")."""
    rows = [line.split("\t") for line in output.splitlines()]
    return [(row[0][:1], row[-1]) for row in rows if len(row) >= 2]


def staged_files(cwd):
    """The staged (status, path) tuples for the repository at `cwd`, or [] when git cannot say."""
    command = ["git", "diff", "--cached", "--name-status"]
    try:
        result = subprocess.run(
            command, cwd=cwd, capture_output=True, text=True, errors="replace", timeout=GIT_TIMEOUT_SECONDS
        )
    except (OSError, subprocess.SubprocessError):
        return []
    if result.returncode != 0:
        return []
    return parse_name_status(result.stdout)


def handle_shell_guard(event, staged_lookup):
    """Decide on one Bash call. Returns the hook's PreToolUse output as a dict, or None for no opinion."""
    return pre_tool_use_output(decide_shell_guard(event, staged_lookup))


def handle_with_git_lookup(event):
    """Handle the event with the real staged-file lookup, run in the event's working directory."""
    return handle_shell_guard(event, functools.partial(staged_files, event.get("cwd")))


def main():
    """Read one hook event from stdin and print the guard's JSON output, if any. Always exits 0 and fails open."""
    run_hook(handle_with_git_lookup)


if __name__ == "__main__":
    main()

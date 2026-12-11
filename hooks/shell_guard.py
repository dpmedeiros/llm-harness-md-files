#!/usr/bin/env python3
"""Shell guard: a PreToolUse hook for Bash calls (rules 7 and 8).

- Rule 7: a segment whose command word is `javap` is denied. Read the library's sources jar instead.
- Rule 8: a `git commit` adding a script without a matching staged test asks for confirmation.

Every gate is a proxy: it proves a command matched, not that the command was understood. The checks are discipline
aids, not security controls, so any internal error allows the call and prints a visible warning. The guard keeps no
ledger and needs no guides directory. Git lookups in `staged_files` inspect the index.

Known gaps, not handled: `bash -c "javap X"`, `$(javap X)` and edits made through Bash.
"""
import functools
import os
from pathlib import PurePosixPath
import subprocess
import sys
from typing import NamedTuple

# Python leaves this script's directory off sys.path under PYTHONSAFEPATH=1 or -P, and the shared modules live in it.
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))

from gate_rules import extension_of, is_code_file  # noqa: E402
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
SHELL_EXTENSIONS = frozenset(".sh .bash .zsh .ksh .fish .ps1 .cmd .bat".split())
SCRIPT_DIRECTORIES = frozenset(["script", "scripts", "bin", "hooks", "tools"])
INTERPRETED_EXTENSIONS = frozenset(".py .rb .js .mjs .cjs .ts .pl .php .lua .awk .r .groovy .kts".split())
TEST_EXTENSIONS = SHELL_EXTENSIONS | INTERPRETED_EXTENSIONS | {".bats"}


class StagedFile(NamedTuple):
    status: str
    path: str
    executable_script: bool = False

JAVAP_REASON = (
    "javap is not allowed. Download the sources jar for the library (mvn dependency:get "
    "-Dartifact=<groupId>:<artifactId>:<version>:jar:sources), unzip it from the local repository and read the "
    ".java files instead."
)
COMMIT_REASON = "This commit stages no test file matching the following new scripts. Confirm the missing tests: "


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
    return in_test_directory or is_test_name(name) or extension_of(name) == ".bats"


def is_script(entry):
    extension = extension_of(entry.path)
    directory = os.path.dirname(entry.path).split("/")
    in_script_directory = not SCRIPT_DIRECTORIES.isdisjoint(directory)
    return entry.executable_script or extension in SHELL_EXTENSIONS or (
        in_script_directory and extension in INTERPRETED_EXTENSIONS
    )


def tested_stem(path):
    """Return the script stem identified by a conventional test file, or None."""
    if not (is_code_file(path) or extension_of(path) in TEST_EXTENSIONS):
        return None
    stem = os.path.splitext(os.path.basename(path))[0]
    if stem.startswith(TEST_NAME_PREFIX):
        return stem[len(TEST_NAME_PREFIX):]
    for suffix in TEST_STEM_SUFFIXES:
        if stem.endswith(suffix):
            return stem[:-len(suffix)]
    if is_test_file(path):
        return stem
    return None


def association_directories(path, conventional_directories):
    """Look for companions beside the file or beside its nearest conventional directory."""
    parents = PurePosixPath(path).parents
    for directory in parents:
        if directory.name in conventional_directories:
            return {parents[0], directory.parent}
    return {parents[0]}


def matching_script(test_path, scripts):
    """Prefer the closest directory when two added scripts share a name. An ambiguous test covers neither."""
    subject = tested_stem(test_path)
    if not subject:
        return None
    test_directories = association_directories(test_path, TEST_DIRECTORIES)
    candidates = [
        path for path in scripts if os.path.splitext(os.path.basename(path))[0] == subject
        and not test_directories.isdisjoint(association_directories(path, SCRIPT_DIRECTORIES))
    ]
    if not candidates:
        return None
    by_directory = sorted((len(os.path.commonpath((test_path, path))), path) for path in candidates)
    if len(by_directory) > 1 and by_directory[-1][0] == by_directory[-2][0]:
        return None
    return by_directory[-1][1]


def decide_commit(staged):
    """Rule 8: ask about each newly added script that lacks a matching staged test."""
    entries = [StagedFile(*row) for row in staged]
    scripts = [
        entry.path for entry in entries if entry.status == ADDED_STATUS and not is_test_file(entry.path)
        and is_script(entry)
    ]
    if not scripts:
        return None
    covered = {matching_script(entry.path, scripts) for entry in entries if entry.status in STAGED_TEST_STATUSES}
    uncovered = [path for path in scripts if path not in covered]
    if not uncovered:
        return None
    return Decision(ASK, COMMIT_REASON + ", ".join(uncovered))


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


def staged_shebang(cwd, path):
    """Check the first line in the index, including when the working copy has changed or disappeared."""
    result = subprocess.run(
        ["git", "grep", "--cached", "--no-color", "-I", "-h", "-n", "-m1", "^#!", "--", ":(top,literal)" + path],
        cwd=cwd, capture_output=True, timeout=GIT_TIMEOUT_SECONDS,
    )
    if result.returncode == 1:  # git grep found no matching line
        return False
    result.check_returncode()
    return result.stdout.startswith(b"1:#!")


def classify_staged_file(cwd, entry, mode, failed_probes):
    if entry.status != ADDED_STATUS or mode != b"100755" or is_script(entry) or is_test_file(entry.path):
        return entry
    try:
        return entry._replace(executable_script=staged_shebang(cwd, entry.path))
    except (OSError, subprocess.SubprocessError):
        failed_probes.append(entry.path)
        return entry


def parse_staged_files(output, cwd, failed_probes):
    """With --diff-filter=AM, each raw header has exactly one NUL-delimited path."""
    fields = iter(output.split(b"\0")[:-1])
    entries = []
    for header, raw_path in zip(fields, fields):
        _, mode, _, _, status = header.split()
        if mode not in (b"100644", b"100755"):
            continue
        entry = StagedFile(status.decode("ascii"), os.fsdecode(raw_path))
        entries.append(classify_staged_file(cwd, entry, mode, failed_probes))
    return entries


def staged_files(cwd, failed_probes):
    """Return added and modified index entries, or [] when git cannot say."""
    command = ["git", "diff", "--cached", "--raw", "--diff-filter=AM", "-z"]
    try:
        result = subprocess.run(
            command, cwd=cwd, capture_output=True, timeout=GIT_TIMEOUT_SECONDS
        )
        if result.returncode != 0:
            return []
        return parse_staged_files(result.stdout, cwd, failed_probes)
    except (OSError, subprocess.SubprocessError):
        return []


def handle_shell_guard(event, staged_lookup):
    """Decide on one Bash call. Returns the hook's PreToolUse output as a dict, or None for no opinion."""
    return pre_tool_use_output(decide_shell_guard(event, staged_lookup))


def handle_with_git_lookup(event):
    """Handle the event with the real staged-file lookup, run in the event's working directory."""
    failed_probes = []
    lookup = functools.partial(staged_files, event.get("cwd"), failed_probes)
    output = handle_shell_guard(event, lookup)
    if failed_probes:
        warning = "Harness gate could not read these staged executables: " + ", ".join(failed_probes)
        return {**(output or {}), "systemMessage": warning}
    return output


def main():
    """Read one hook event from stdin and print the guard's JSON output, if any. Always exits 0 and fails open."""
    run_hook(handle_with_git_lookup)


if __name__ == "__main__":
    main()

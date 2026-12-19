#!/usr/bin/env python3
"""Deny Bash commands that run javap and direct the caller to the Java sources."""
import os
import sys

# Python leaves this script's directory off sys.path under PYTHONSAFEPATH=1 or -P.
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))

from hook_io import DENY, Decision, pre_tool_use_output, run_hook  # noqa: E402
from shell_commands import bash_segments  # noqa: E402

JAVAP_COMMAND = "javap"
JAVAP_REASON = (
    "javap is not allowed. Download the sources jar for the library (mvn dependency:get "
    "-Dartifact=<groupId>:<artifactId>:<version>:jar:sources), unzip it from the local repository and read the "
    ".java files instead."
)


def decide_javap(segments):
    """Deny a segment that runs javap."""
    if any(segment[0] == JAVAP_COMMAND for segment in segments):
        return Decision(DENY, JAVAP_REASON)
    return None


def decide_shell_guard(event):
    command = (event.get("tool_input") or {}).get("command") or ""
    return decide_javap(bash_segments(command))


def handle_shell_guard(event):
    """Return the Bash decision as PreToolUse output, or None when no segment runs javap."""
    return pre_tool_use_output(decide_shell_guard(event))


def main():
    """Read one hook event from stdin and print the guard's JSON output, if any. Always exits 0 and fails open."""
    run_hook(handle_shell_guard)


if __name__ == "__main__":
    main()

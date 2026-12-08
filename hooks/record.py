#!/usr/bin/env python3
"""Record: a PostToolUse and UserPromptExpansion hook that appends what an agent did to the ledger.

It logs each Read, each Skill call or typed slash command and each ReportFindings call, so `read_gate.py` and
`review_heading.py` can check them later. It never decides anything and prints nothing, except a visible warning when
it fails. The ledger is a discipline aid, not a security control, so any internal error prints a warning and exits 0.
"""
import os
import sys

# Python leaves this script's directory off sys.path under PYTHONSAFEPATH=1 or -P, and the shared modules live in it.
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))

from hook_io import run_hook  # noqa: E402
from ledger_state import ledger_entries  # noqa: E402
from ledger_store import append_to_ledger, default_ledger_root  # noqa: E402


def handle_record(event, ledger_root):
    """Append the ledger entries for one event. Returns None always: recording never decides."""
    append_to_ledger(ledger_root, event, ledger_entries(event))
    return None


def handle_with_default_ledger(event):
    return handle_record(event, default_ledger_root())


def main():
    """Read one hook event from stdin and record it. Always exits 0 and fails open."""
    run_hook(handle_with_default_ledger)


if __name__ == "__main__":
    main()

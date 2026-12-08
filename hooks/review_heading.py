#!/usr/bin/env python3
"""Review heading: a Stop hook that blocks a review turn whose reply lacks the clean code section (rule 9).

The ledger that `record.py` writes says whether this turn ran a review. The hook blocks the first stop of such a turn
when the reply has no `## Clean code and architecture` heading. Every gate is a proxy: it proves a heading is present,
not that the guides were applied. The check is a discipline aid, not a security control, so any internal error allows
the stop and prints a visible warning.
"""
import os
import sys

# Python leaves this script's directory off sys.path under PYTHONSAFEPATH=1 or -P, and the shared modules live in it.
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))

from hook_io import BLOCK, Decision, run_hook, stop_output  # noqa: E402
from ledger_state import review_is_open, state_from_entries  # noqa: E402
from ledger_store import default_ledger_root, main_entries  # noqa: E402

REQUIRED_HEADING = "## Clean code and architecture"
STOP_REASON = (
    "This turn ran a review. Add a section headed '" + REQUIRED_HEADING + "' that applies CLEAN_CODE.md and "
    "CLEAN_ARCHITECTURE.md to the same diff, then finish."
)


def decide_review_heading(event, state):
    """Rule 9: block the first stop of a review turn whose reply lacks the clean code section."""
    if event.get("stop_hook_active"):
        return None
    if not review_is_open(state, event.get("prompt_id")):
        return None
    if REQUIRED_HEADING in (event.get("last_assistant_message") or ""):
        return None
    return Decision(BLOCK, STOP_REASON)


def handle_review_heading(event, ledger_root):
    """Decide on one Stop event from the main thread's ledger. Returns the hook's Stop output as a dict, or None."""
    state = state_from_entries(main_entries(ledger_root, event))
    return stop_output(decide_review_heading(event, state))


def handle_with_default_ledger(event):
    return handle_review_heading(event, default_ledger_root())


def main():
    """Read one hook event from stdin and print the hook's JSON output, if any. Always exits 0 and fails open."""
    run_hook(handle_with_default_ledger)


if __name__ == "__main__":
    main()

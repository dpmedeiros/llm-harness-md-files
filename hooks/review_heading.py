#!/usr/bin/env python3
"""Review heading: a Stop hook that blocks a review reply that lacks the clean code section (rule 9).

The ledger says whether a review is open: `record.py` writes the `review` entries and this hook writes the `unreview`
entries. A review stays open until the first Stop that finds its task no longer running, so a review launched in the
background is checked when its findings arrive, not when the turn that launched it ends. That Stop blocks the reply
when no line of it is the `## Clean code and architecture` heading (trailing spaces, tabs and carriage returns aside),
and the hook closes the review so the same review is never blocked twice. A sentence, list item, quote or inline code
that only mentions the heading text does not count, but a heading line quoted inside a fenced code block does. Every
gate is a proxy: it proves a heading is present, not that the guides were applied. The check is a discipline aid, not a
security control, so any internal error allows the stop and prints a visible warning.
"""
import os
import sys

# Python leaves this script's directory off sys.path under PYTHONSAFEPATH=1 or -P, and the shared modules live in it.
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))

from hook_io import BLOCK, Decision, run_hook, stop_output  # noqa: E402
from ledger_state import open_review_is_running, review_is_open, state_from_entries, unreview_entry  # noqa: E402
from ledger_store import append_to_ledger, default_ledger_root, main_entries  # noqa: E402

REQUIRED_HEADING = "## Clean code and architecture"
STOP_REASON = (
    "This turn ran a review. Add a section headed '" + REQUIRED_HEADING + "' that applies CLEAN_CODE.md and "
    "CLEAN_ARCHITECTURE.md to the same diff, then finish."
)


def has_heading_line(message):
    """True when some line of the message is the required heading, ignoring only trailing spaces, tabs and CRs.

    A line ends at a line feed only, so a lone carriage return does not end a line.
    """
    return any(line.rstrip(" \t\r") == REQUIRED_HEADING for line in message.split("\n"))


def review_awaits_check(event, state):
    """True when a review is open and its task is no longer running, so this Stop is the one that checks it."""
    return review_is_open(state) and not open_review_is_running(state, event.get("background_tasks"))


def decide_review_heading(event, state):
    """Rule 9: block the first stop after a review finished whose reply lacks the clean code section."""
    if not review_awaits_check(event, state):
        return None
    if event.get("stop_hook_active"):
        return None
    if has_heading_line(event.get("last_assistant_message") or ""):
        return None
    return Decision(BLOCK, STOP_REASON)


def handle_review_heading(event, ledger_root):
    """Decide on one Stop event from the main thread's ledger. Returns the hook's Stop output as a dict, or None.

    Whenever a review is open and its task is not running, it first appends an `unreview` entry to the main ledger,
    which closes the review even when the reply is allowed. A write error propagates, so `run_hook` fails open and
    the same review is never blocked twice.
    """
    state = state_from_entries(main_entries(ledger_root, event))
    decision = decide_review_heading(event, state)
    if review_awaits_check(event, state):
        append_to_ledger(ledger_root, event, [unreview_entry()])
    return stop_output(decision)


def handle_with_default_ledger(event):
    return handle_review_heading(event, default_ledger_root())


def main():
    """Read one hook event from stdin and print the hook's JSON output, if any. Always exits 0 and fails open."""
    run_hook(handle_with_default_ledger)


if __name__ == "__main__":
    main()

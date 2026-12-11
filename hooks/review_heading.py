#!/usr/bin/env python3
"""Review heading: a Stop hook that blocks a review reply that skipped the clean code section or engineering-writing.

The ledger says whether a review is open: `record.py` writes the `review` entries and this hook writes the `unreview`
entries. A review stays open until the first Stop that finds its task no longer running, so a review launched in the
background is checked when its findings arrive, not when the turn that launched it ends. That Stop (rule 9) blocks the
reply unless some line of it is the `## Clean code and architecture` heading (trailing spaces, tabs and carriage
returns aside). When the engineering-writing skill is installed under the Claude config directory (`CLAUDE_CONFIG_DIR`,
or `~/.claude` when that is unset), the Stop also requires the main ledger to record a call to that skill after the
latest review; otherwise the check is the heading alone and the block reason does not mention engineering-writing. The
block reason names each missing requirement, and the hook closes the review so the same review is never blocked twice.
A sentence, list item, quote or inline code that only mentions the heading text does not count, but a heading line
quoted inside a fenced code block does. Every gate is a proxy: it proves a skill call and a heading are present, not
that the guides were applied or the layout followed. The check is a discipline aid, not a security control, so any
internal error allows the stop and prints a visible warning.
"""
import os
import sys

# Python leaves this script's directory off sys.path under PYTHONSAFEPATH=1 or -P, and the shared modules live in it.
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))

from hook_io import BLOCK, Decision, run_hook, stop_output  # noqa: E402
from installed_skills import engineering_writing_installed  # noqa: E402
from ledger_state import (  # noqa: E402
    engineering_writing_after_review,
    open_review_is_running,
    review_is_open,
    state_from_entries,
    unreview_entry,
)
from ledger_store import append_to_ledger, default_ledger_root, main_entries  # noqa: E402

REQUIRED_HEADING = "## Clean code and architecture"
CONFIG_DIR_VARIABLE = "CLAUDE_CONFIG_DIR"
DEFAULT_CONFIG_DIR = "~/.claude"
ENGINEERING_WRITING_INSTRUCTION = (
    "Invoke the engineering-writing:engineering-writing skill and rewrite the report using its code review report "
    "layout."
)
HEADING_INSTRUCTION = (
    "Add a section headed '" + REQUIRED_HEADING + "' that applies CLEAN_CODE.md and CLEAN_ARCHITECTURE.md to the same "
    "diff."
)


def has_heading_line(message):
    """True when some line of the message is the required heading, ignoring only trailing spaces, tabs and CRs.

    A line ends at a line feed only, so a lone carriage return does not end a line.
    """
    return any(line.rstrip(" \t\r") == REQUIRED_HEADING for line in message.split("\n"))


def review_awaits_check(event, state):
    """True when a review is open and its task is no longer running, so this Stop is the one that checks it."""
    return review_is_open(state) and not open_review_is_running(state, event.get("background_tasks"))


def stop_reason(missing_engineering_writing, missing_heading):
    """The block reason: this turn ran a review, then one instruction for each missing requirement."""
    instructions = []
    if missing_engineering_writing:
        instructions.append(ENGINEERING_WRITING_INSTRUCTION)
    if missing_heading:
        instructions.append(HEADING_INSTRUCTION)
    return "This turn ran a review. " + " ".join(instructions) + " Then finish."


def decide_review_heading(event, state, engineering_writing_available):
    """Rule 9: block the first stop after a review finished unless the heading is there and, when the
    engineering-writing skill is available, it ran after the review.

    Pure: the caller says whether the skill is available. The reason names whichever requirement is missing.
    """
    if not review_awaits_check(event, state):
        return None
    if event.get("stop_hook_active"):
        return None
    missing_engineering_writing = engineering_writing_available and not engineering_writing_after_review(state)
    missing_heading = not has_heading_line(event.get("last_assistant_message") or "")
    if not (missing_engineering_writing or missing_heading):
        return None
    return Decision(BLOCK, stop_reason(missing_engineering_writing, missing_heading))


def handle_review_heading(event, ledger_root, config_dir):
    """Decide on one Stop event from the main thread's ledger. Returns the hook's Stop output as a dict, or None.

    The engineering-writing call is required only when that skill is installed under `config_dir`. Whenever a review
    is open and its task is not running, it first appends an `unreview` entry to the main ledger, which closes the
    review even when the reply is allowed. A write error propagates, so `run_hook` fails open and the same review is
    never blocked twice.
    """
    state = state_from_entries(main_entries(ledger_root, event))
    decision = decide_review_heading(event, state, engineering_writing_installed(config_dir))
    if review_awaits_check(event, state):
        append_to_ledger(ledger_root, event, [unreview_entry()])
    return stop_output(decision)


def default_config_dir():
    """The Claude config directory: `CLAUDE_CONFIG_DIR` when set, otherwise `~/.claude`."""
    return os.environ.get(CONFIG_DIR_VARIABLE) or os.path.expanduser(DEFAULT_CONFIG_DIR)


def handle_with_default_ledger(event):
    return handle_review_heading(event, default_ledger_root(), default_config_dir())


def main():
    """Read one hook event from stdin and print the hook's JSON output, if any. Always exits 0 and fails open."""
    run_hook(handle_with_default_ledger)


if __name__ == "__main__":
    main()

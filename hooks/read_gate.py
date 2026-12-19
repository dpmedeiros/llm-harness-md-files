#!/usr/bin/env python3
"""Require a read of the authoring guide before editing agent instruction files."""
import os
import sys

# Python leaves this script's directory off sys.path under PYTHONSAFEPATH=1 or -P.
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))

from hook_io import DENY, Decision, pre_tool_use_output, run_hook  # noqa: E402
from ledger_state import DOCS_DIR_NAME, state_from_entries, was_read  # noqa: E402
from ledger_store import default_ledger_root, effective_entries  # noqa: E402

EDIT_PATH_FIELDS = {
    "Edit": "file_path",
    "Write": "file_path",
    "MultiEdit": "file_path",
    "NotebookEdit": "notebook_path",
}

SKILL_FILE_NAME = "SKILL.md"
SKILLS_DIRECTORY = "skills"
INSTRUCTION_FILE_NAMES = frozenset(["AGENTS.md", "CLAUDE.md"])
DIRECT_CHILD_INSTRUCTION_DIRECTORIES = frozenset(["agents", "commands"])
NESTED_INSTRUCTION_DIRECTORIES = frozenset(["hooks", DOCS_DIR_NAME])
INDEPENDENT_IMPLEMENTATION_GUIDES = "guides/independent-implementation"
MARKDOWN_EXTENSION = ".md"
AUTHORING_GUIDE = "SKILL_AUTHORING.md"
AUTHORING_SKILL_HINT = "The harness-gate:check-instruction-and-plugin-changes skill covers instruction changes."


def default_docs_root():
    """The guides directory next to `hooks/`, resolved from this file for symlinked installs."""
    plugin_root = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
    return os.path.join(plugin_root, DOCS_DIR_NAME)


def edited_path(event):
    field = EDIT_PATH_FIELDS[event["tool_name"]]
    return (event.get("tool_input") or {}).get(field) or ""


def is_skill_file(path):
    """A file named SKILL.md, or a file at least two levels below a `skills` directory."""
    parts = path.split("/")
    return parts[-1] == SKILL_FILE_NAME or SKILLS_DIRECTORY in parts[:-2]


def is_instruction_file(path):
    """Match skill files, agent instructions and Markdown in the configured instruction directories."""
    if is_skill_file(path):
        return True
    parts = path.split("/")
    if parts[-1] in INSTRUCTION_FILE_NAMES:
        return True
    if os.path.splitext(path)[1].lower() != MARKDOWN_EXTENSION:
        return False
    directories = parts[:-1]
    if directories and directories[-1] in DIRECT_CHILD_INSTRUCTION_DIRECTORIES:
        return True
    return (
        any(directory in NESTED_INSTRUCTION_DIRECTORIES for directory in directories)
        or f"/{INDEPENDENT_IMPLEMENTATION_GUIDES}/" in f"/{path}"
    )


def decide_edit(event, state, docs_root):
    path = edited_path(event)
    if not is_instruction_file(path) or was_read(state, AUTHORING_GUIDE):
        return None
    guide = os.path.join(docs_root, AUTHORING_GUIDE)
    reason = f"Read these files in full before editing {path}, then retry.\n- {guide}\n{AUTHORING_SKILL_HINT}"
    return Decision(DENY, reason)


def decide_read_gate(event, state, docs_root):
    """Return a decision for an edit event, or None when the event needs no authoring guide read."""
    if event.get("tool_name") not in EDIT_PATH_FIELDS:
        return None
    return decide_edit(event, state, docs_root)


def handle_read_gate(event, ledger_root, docs_root):
    """Decide on one PreToolUse event from the calling agent's ledger."""
    state = state_from_entries(effective_entries(ledger_root, event))
    return pre_tool_use_output(decide_read_gate(event, state, docs_root))


def handle_with_default_roots(event):
    return handle_read_gate(event, default_ledger_root(), default_docs_root())


def main():
    """Read one hook event from stdin and print the gate's JSON output, if any. Always exits 0 and fails open."""
    run_hook(handle_with_default_roots)


if __name__ == "__main__":
    main()

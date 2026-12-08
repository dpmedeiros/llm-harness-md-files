"""Ledger state: what an agent did, as ledger entries, and what those entries say, as a `State`.

Pure, with no file I/O. `ledger_store` persists the entries. Callers treat `State` as opaque and ask it through
`was_read`, `reduction_review_done` and `review_is_open`.
"""
import collections

from gate_rules import DOCS_DIR_NAME, EXEMPT_REVIEW_PREFIXES, has_path_suffix, is_review_skill, last_segment

MAIN_AGENT_KEY = "main"

KIND_READ = "read"
KIND_SKILL = "skill"
KIND_REVIEW = "review"
KIND_UNREVIEW = "unreview"

REDUCTION_SKILL_NAME = "architectural-reduction-review"
REDUCTION_SKILL_FILE = REDUCTION_SKILL_NAME + "/SKILL.md"

State = collections.namedtuple("State", ["reads", "skills", "open_reviews"])


def is_main_thread(event):
    """A missing or empty `agent_id` is the main thread; any other value is a subagent."""
    return not event.get("agent_id")


def agent_key(event):
    """The name of the calling agent's ledger: its `agent_id`, or `main` for the main thread."""
    return event.get("agent_id") or MAIN_AGENT_KEY


def opens_review(name):
    """A review skill that must end with the clean code section. The standards-review skill is exempt."""
    return is_review_skill(name) and not name.startswith(EXEMPT_REVIEW_PREFIXES)


def read_entries(tool_input):
    path = tool_input.get("file_path")
    return [{"kind": KIND_READ, "path": path}] if path else []


def skill_entries(name, prompt_id):
    if not name:
        return []
    entries = [{"kind": KIND_SKILL, "name": name}]
    if opens_review(name):
        entries.append({"kind": KIND_REVIEW, "prompt_id": prompt_id})
    return entries


def post_tool_entries(event):
    tool_name = event.get("tool_name")
    tool_input = event.get("tool_input") or {}
    if tool_name == "Read":
        return read_entries(tool_input)
    if tool_name == "Skill":
        return skill_entries(tool_input.get("skill"), event.get("prompt_id"))
    if tool_name == "ReportFindings":
        return [{"kind": KIND_UNREVIEW, "prompt_id": event.get("prompt_id")}]
    return []


def expansion_entries(event):
    if event.get("expansion_type") != "slash_command":
        return []
    return skill_entries(event.get("command_name"), event.get("prompt_id"))


def ledger_entries(event):
    """The ledger entries to append for a PostToolUse or UserPromptExpansion event. Pure; never changes `event`."""
    hook_event_name = event.get("hook_event_name")
    if hook_event_name == "PostToolUse":
        return post_tool_entries(event)
    if hook_event_name == "UserPromptExpansion":
        return expansion_entries(event)
    return []


def field_values(entries, kind, field):
    return frozenset(entry[field] for entry in entries if entry.get("kind") == kind and field in entry)


def open_review_prompts(entries):
    """Prompt ids whose latest review-or-unreview entry is a review. A later unreview closes the review."""
    latest = {
        entry.get("prompt_id"): entry["kind"]
        for entry in entries
        if entry.get("kind") in (KIND_REVIEW, KIND_UNREVIEW)
    }
    return frozenset(prompt_id for prompt_id, kind in latest.items() if kind == KIND_REVIEW)


def state_from_entries(entries):
    """Fold ledger entries (oldest first) into a State. Callers treat the State as opaque."""
    return State(
        reads=field_values(entries, KIND_READ, "path"),
        skills=field_values(entries, KIND_SKILL, "name"),
        open_reviews=open_review_prompts(entries),
    )


def was_read(state, relative):
    """True when a read path ends with the guide's path under the docs directory, wherever that is installed."""
    suffix = DOCS_DIR_NAME + "/" + relative
    return any(has_path_suffix(path, suffix) for path in state.reads)


def reduction_review_done(state):
    skill_called = any(last_segment(name) == REDUCTION_SKILL_NAME for name in state.skills)
    skill_read = any(has_path_suffix(path, REDUCTION_SKILL_FILE) for path in state.reads)
    return skill_called or skill_read


def review_is_open(state, prompt_id):
    """True when the turn `prompt_id` ran a review that no later `unreview` entry closed."""
    return prompt_id in state.open_reviews

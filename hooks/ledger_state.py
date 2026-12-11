"""Ledger state: what happened, as ledger entries, and what those entries say, as a `State`.

Pure, with no file I/O. `ledger_store` persists the entries. Callers treat `State` as opaque and ask it through
`was_read`, `reduction_review_done`, `review_is_open`, `open_review_is_running` and `engineering_writing_after_review`.
"""
import collections

from gate_rules import (
    DOCS_DIR_NAME,
    ENGINEERING_WRITING_SKILL_NAME,
    EXEMPT_REVIEW_PREFIXES,
    has_path_suffix,
    is_review_skill,
    last_segment,
)

MAIN_AGENT_KEY = "main"

KIND_READ = "read"
KIND_SKILL = "skill"
KIND_REVIEW = "review"
KIND_UNREVIEW = "unreview"

REDUCTION_SKILL_NAME = "architectural-reduction-review"
REDUCTION_SKILL_FILE = REDUCTION_SKILL_NAME + "/SKILL.md"

RUNNING_TASK_STATUS = "running"

State = collections.namedtuple("State", ["reads", "skills", "open_reviews", "skills_after_review"])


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


def review_entry(tool_response):
    """A review entry. It holds the `agentId` of the forked task when the response is a dict that carries one."""
    task_id = tool_response.get("agentId") if isinstance(tool_response, dict) else None
    if isinstance(task_id, str) and task_id:
        return {"kind": KIND_REVIEW, "task_id": task_id}
    return {"kind": KIND_REVIEW}


def unreview_entry():
    return {"kind": KIND_UNREVIEW}


def skill_entries(name, tool_response=None):
    if not name:
        return []
    entries = [{"kind": KIND_SKILL, "name": name}]
    if opens_review(name):
        entries.append(review_entry(tool_response))
    return entries


def post_tool_entries(event):
    tool_name = event.get("tool_name")
    tool_input = event.get("tool_input") or {}
    if tool_name == "Read":
        return read_entries(tool_input)
    if tool_name == "Skill":
        return skill_entries(tool_input.get("skill"), event.get("tool_response"))
    return []


def expansion_entries(event):
    if event.get("expansion_type") != "slash_command":
        return []
    return skill_entries(event.get("command_name"))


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


def latest_unreview_index(entries):
    """The index of the latest unreview entry, or -1 when there is none."""
    indexes = [index for index, entry in enumerate(entries) if entry.get("kind") == KIND_UNREVIEW]
    return indexes[-1] if indexes else -1


def open_review_task_ids(entries):
    """The task id of each review after the latest unreview, oldest first; None for a review that has no task id."""
    unclosed = entries[latest_unreview_index(entries) + 1:]
    return tuple(entry.get("task_id") for entry in unclosed if entry.get("kind") == KIND_REVIEW)


def latest_review_index(entries):
    """The index of the latest review entry, or -1 when there is none."""
    indexes = [index for index, entry in enumerate(entries) if entry.get("kind") == KIND_REVIEW]
    return indexes[-1] if indexes else -1


def skill_names_after_latest_review(entries):
    """The skill names recorded after the latest review entry, oldest first; empty when no review was recorded.

    A review skill's own skill entry precedes its review entry, so it never counts as being after its own review.
    """
    index = latest_review_index(entries)
    if index < 0:
        return ()
    return tuple(entry["name"] for entry in entries[index + 1:] if entry.get("kind") == KIND_SKILL and "name" in entry)


def state_from_entries(entries):
    """Fold ledger entries (oldest first) into a State. Callers treat the State as opaque."""
    return State(
        reads=field_values(entries, KIND_READ, "path"),
        skills=field_values(entries, KIND_SKILL, "name"),
        open_reviews=open_review_task_ids(entries),
        skills_after_review=skill_names_after_latest_review(entries),
    )


def was_read(state, relative):
    """True when a read path ends with the guide's path under the docs directory, wherever that is installed."""
    suffix = DOCS_DIR_NAME + "/" + relative
    return any(has_path_suffix(path, suffix) for path in state.reads)


def reduction_review_done(state):
    skill_called = any(last_segment(name) == REDUCTION_SKILL_NAME for name in state.skills)
    skill_read = any(has_path_suffix(path, REDUCTION_SKILL_FILE) for path in state.reads)
    return skill_called or skill_read


def review_is_open(state):
    """True when a review ran that no later `unreview` entry closed."""
    return bool(state.open_reviews)


def engineering_writing_after_review(state):
    """True when the engineering-writing skill was called after the latest review, under any plugin qualifier."""
    return any(last_segment(name) == ENGINEERING_WRITING_SKILL_NAME for name in state.skills_after_review)


def is_running_task_of(task, task_ids):
    """True when a `background_tasks` item is a dict that is running and has one of the ids."""
    return isinstance(task, dict) and task.get("status") == RUNNING_TASK_STATUS and task.get("id") in task_ids


def open_review_is_running(state, background_tasks):
    """True when a Stop event's `background_tasks` lists a running task that an open review launched.

    A missing or malformed `background_tasks` counts as no running tasks, and a review without a task id never matches.
    """
    if not isinstance(background_tasks, list):
        return False
    task_ids = tuple(task_id for task_id in state.open_reviews if task_id is not None)
    return any(is_running_task_of(task, task_ids) for task in background_tasks)

"""Record completed file reads and recover the read paths for the current agent."""

DOCS_DIR_NAME = "dpmedeiros-llm-harness"
MAIN_AGENT_KEY = "main"
KIND_READ = "read"


def agent_key(event):
    """The name of the calling agent's ledger: its `agent_id`, or `main` for the main thread."""
    return event.get("agent_id") or MAIN_AGENT_KEY


def ledger_entries(event):
    """Record a PostToolUse Read event that identifies a path."""
    if event.get("hook_event_name") != "PostToolUse" or event.get("tool_name") != "Read":
        return []
    path = (event.get("tool_input") or {}).get("file_path")
    return [{"kind": KIND_READ, "path": path}] if isinstance(path, str) and path else []


def state_from_entries(entries):
    """Collect the read paths, ignoring older ledger entries for skills and reviews."""
    return frozenset(
        entry["path"] for entry in entries if entry.get("kind") == KIND_READ and isinstance(entry.get("path"), str)
    )


def was_read(state, relative):
    """True when a read path ends with the guide's path under the docs directory, wherever that is installed."""
    suffix = DOCS_DIR_NAME + "/" + relative
    return any(path == suffix or path.endswith("/" + suffix) for path in state)

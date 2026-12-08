"""Shared fixtures for the hook tests.

The suite runs under ``python3 -I``, which drops the working directory from ``sys.path``. ``load_module`` adds the
hooks directory and imports a module on first use, so a missing module fails each test on its own instead of breaking
test collection.

State is never built by hand: tests feed synthetic events through ``ledger_entries`` and ``state_from_entries``, or
record events with ``handle_record`` and let the handlers load them back from the ledger directory.
"""
import collections
import importlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(TESTS_DIR)
HOOKS_DIR = os.path.join(REPO_ROOT, "hooks")
DOCS_DIR_NAME = "dpmedeiros-llm-harness"
HEADING = "## Clean code and architecture"

SESSION_ID = "session-1"
OTHER_SESSION_ID = "session-2"
PROMPT_ID = "prompt-1"
OTHER_PROMPT_ID = "prompt-2"
WORKING_DIRECTORY = "/work/project"

Actor = collections.namedtuple("Actor", ["agent_id", "agent_type"])
MAIN = Actor(None, None)
EMPTY_AGENT_ID = Actor("", "")
SUBAGENT = Actor("agent-1", "general-purpose")
OTHER_SUBAGENT = Actor("agent-2", "general-purpose")
FORK = Actor("fork-1", "fork")


def load_module(name):
    """Import a module from the hooks directory on first use, so each test fails on its own while it is missing."""
    if HOOKS_DIR not in sys.path:
        sys.path.insert(0, HOOKS_DIR)
    return importlib.import_module(name)


def script_path(script_name):
    return os.path.join(HOOKS_DIR, script_name)


def event_of(hook_event_name, actor, prompt_id, session_id, **fields):
    event = {
        "hook_event_name": hook_event_name,
        "session_id": session_id,
        "prompt_id": prompt_id,
        "cwd": WORKING_DIRECTORY,
    }
    if actor.agent_id is not None:
        event["agent_id"] = actor.agent_id
        event["agent_type"] = actor.agent_type
    event.update(fields)
    return event


def tool_event(hook_event_name, tool_name, tool_input, actor, prompt_id, session_id):
    return event_of(hook_event_name, actor, prompt_id, session_id, tool_name=tool_name, tool_input=tool_input)


def post_read(path, actor=MAIN, prompt_id=PROMPT_ID, session_id=SESSION_ID):
    return tool_event("PostToolUse", "Read", {"file_path": path}, actor, prompt_id, session_id)


def post_skill(name, actor=MAIN, prompt_id=PROMPT_ID, session_id=SESSION_ID):
    return tool_event("PostToolUse", "Skill", {"skill": name}, actor, prompt_id, session_id)


def post_report_findings(actor=MAIN, prompt_id=PROMPT_ID, session_id=SESSION_ID):
    return tool_event("PostToolUse", "ReportFindings", {}, actor, prompt_id, session_id)


def post_bash(command, actor=MAIN, prompt_id=PROMPT_ID, session_id=SESSION_ID):
    return tool_event("PostToolUse", "Bash", {"command": command}, actor, prompt_id, session_id)


def post_other_tool(tool_name, actor=MAIN, prompt_id=PROMPT_ID, session_id=SESSION_ID):
    return tool_event("PostToolUse", tool_name, {"pattern": "anything"}, actor, prompt_id, session_id)


def slash_command(name, actor=MAIN, prompt_id=PROMPT_ID, session_id=SESSION_ID, expansion_type="slash_command"):
    return event_of(
        "UserPromptExpansion", actor, prompt_id, session_id, expansion_type=expansion_type, command_name=name
    )


def pre_edit(path, tool_name="Edit", actor=MAIN, prompt_id=PROMPT_ID, session_id=SESSION_ID):
    path_field = "notebook_path" if tool_name == "NotebookEdit" else "file_path"
    return tool_event("PreToolUse", tool_name, {path_field: path}, actor, prompt_id, session_id)


def pre_agent(subagent_type=None, actor=MAIN, prompt_id=PROMPT_ID, session_id=SESSION_ID):
    tool_input = {"description": "do the work", "prompt": "do the work"}
    if subagent_type is not None:
        tool_input["subagent_type"] = subagent_type
    return tool_event("PreToolUse", "Agent", tool_input, actor, prompt_id, session_id)


def pre_skill(name, actor=MAIN, prompt_id=PROMPT_ID, session_id=SESSION_ID):
    return tool_event("PreToolUse", "Skill", {"skill": name}, actor, prompt_id, session_id)


def pre_exit_plan_mode(actor=MAIN, prompt_id=PROMPT_ID, session_id=SESSION_ID):
    return tool_event("PreToolUse", "ExitPlanMode", {"plan": "the plan"}, actor, prompt_id, session_id)


def pre_bash(command, actor=MAIN, prompt_id=PROMPT_ID, session_id=SESSION_ID):
    return tool_event("PreToolUse", "Bash", {"command": command}, actor, prompt_id, session_id)


def pre_other_tool(tool_name, actor=MAIN, prompt_id=PROMPT_ID, session_id=SESSION_ID):
    return tool_event("PreToolUse", tool_name, {"pattern": "anything"}, actor, prompt_id, session_id)


def stop_event(message, stop_hook_active=False, actor=MAIN, prompt_id=PROMPT_ID, session_id=SESSION_ID):
    return event_of(
        "Stop", actor, prompt_id, session_id, last_assistant_message=message, stop_hook_active=stop_hook_active
    )


def staged_lookup_of(*entries):
    """A stand-in for `git diff --cached --name-status`: returns the given (status, path) tuples."""

    def lookup():
        return list(entries)

    return lookup


def files_under(directory):
    """Every file below the directory, or an empty list when the directory does not exist."""
    found = []
    for current, _, names in os.walk(directory):
        found.extend(os.path.join(current, name) for name in names)
    return found


class GateTestCase(unittest.TestCase):
    """Temporary ledger and docs roots, plus helpers that call the hook modules through events."""

    def setUp(self):
        self.workdir = os.path.realpath(tempfile.mkdtemp(prefix="hook-test-"))
        self.addCleanup(shutil.rmtree, self.workdir, ignore_errors=True)
        self.docs_root = os.path.join(self.workdir, DOCS_DIR_NAME)
        os.makedirs(self.docs_root)
        self.ledger_root = os.path.join(self.workdir, "ledger")

    def docs_path(self, relative):
        return os.path.join(self.docs_root, *relative.split("/"))

    def docs_paths(self, *relatives):
        return [self.docs_path(relative) for relative in relatives]

    def add_docs_file(self, relative):
        path = self.docs_path(relative)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as guide_file:
            guide_file.write("guide\n")

    def docs_reads(self, *relatives, actor=MAIN, prompt_id=PROMPT_ID):
        return [post_read(path, actor, prompt_id) for path in self.docs_paths(*relatives)]

    def state_after(self, *events):
        ledger_state = load_module("ledger_state")
        entries = []
        for event in events:
            entries.extend(ledger_state.ledger_entries(event))
        return ledger_state.state_from_entries(entries)

    def decide_read(self, event, after=()):
        state = self.state_after(*after)
        return load_module("read_gate").decide_read_gate(event, state, self.docs_root)

    def decide_shell(self, event, staged=()):
        return load_module("shell_guard").decide_shell_guard(event, staged_lookup_of(*staged))

    def decide_heading(self, event, after=()):
        state = self.state_after(*after)
        return load_module("review_heading").decide_review_heading(event, state)

    def record(self, *events):
        record = load_module("record")
        return [record.handle_record(event, self.ledger_root) for event in events]

    def handle_read(self, event):
        return load_module("read_gate").handle_read_gate(event, self.ledger_root, self.docs_root)

    def handle_shell(self, event, staged=()):
        return load_module("shell_guard").handle_shell_guard(event, staged_lookup_of(*staged))

    def handle_heading(self, event):
        return load_module("review_heading").handle_review_heading(event, self.ledger_root)

    def ledger_file(self, agent_key, session_id=SESSION_ID):
        return os.path.join(self.ledger_root, session_id, agent_key + ".jsonl")

    def ledger_entries_on_disk(self, agent_key, session_id=SESSION_ID):
        with open(self.ledger_file(agent_key, session_id)) as ledger:
            return [json.loads(line) for line in ledger.read().splitlines()]

    def assert_decision(self, decision, kind):
        self.assertIsNotNone(decision)
        self.assertEqual(kind, decision.kind)
        self.assertTrue(decision.reason)

    def assert_denied_naming(self, decision, *paths):
        self.assert_decision(decision, "deny")
        for path in paths:
            self.assertIn(path, decision.reason)

    def assert_reason_omits(self, decision, *paths):
        for path in paths:
            self.assertNotIn(path, decision.reason)

    def assert_pre_tool_use_output(self, output, kind):
        self.assertIsNotNone(output)
        self.assertEqual({"hookSpecificOutput"}, set(output))
        decision = output["hookSpecificOutput"]
        self.assertEqual({"hookEventName", "permissionDecision", "permissionDecisionReason"}, set(decision))
        self.assertEqual("PreToolUse", decision["hookEventName"])
        self.assertEqual(kind, decision["permissionDecision"])
        self.assertTrue(decision["permissionDecisionReason"])

    def assert_stop_block_output(self, output):
        self.assertIsNotNone(output)
        self.assertEqual({"decision", "reason"}, set(output))
        self.assertEqual("block", output["decision"])
        self.assertIn(HEADING, output["reason"])


class ScriptTestCase(GateTestCase):
    """Runs the real entry scripts as subprocesses, with TMPDIR pointed at the temporary working directory.

    The scripts start the way hooks.json starts them, as `python3 <script>`, with the interpreter's default path. The
    scripts import the shared modules that sit beside them, so tests that remove that default (`PYTHONSAFEPATH`) pass
    their own environment. `-B` keeps the interpreter from writing bytecode into the hooks directory.
    """

    def default_ledger_file(self, agent_key, session_id=SESSION_ID):
        return os.path.join(self.workdir, "llm-harness-gate", session_id, agent_key + ".jsonl")

    def script_env(self):
        return dict(os.environ, TMPDIR=self.workdir)

    def run_script(self, script_name, stdin_text, env=None):
        # Importing first keeps a missing script a ModuleNotFoundError in this test, not an exit code from Python.
        load_module(os.path.splitext(script_name)[0])
        return subprocess.run(
            [sys.executable, "-B", script_path(script_name)],
            input=stdin_text,
            capture_output=True,
            text=True,
            timeout=30,
            env=self.script_env() if env is None else env,
        )

    def run_script_on(self, script_name, event, env=None):
        return self.run_script(script_name, json.dumps(event), env)

    def logged_entries(self, agent_key, session_id=SESSION_ID):
        with open(self.default_ledger_file(agent_key, session_id)) as ledger:
            return [json.loads(line) for line in ledger.read().splitlines()]

    def assert_failed_open(self, result):
        self.assertEqual(0, result.returncode, result.stderr)
        output = json.loads(result.stdout)
        self.assertTrue(output["systemMessage"])
        self.assertNotIn("hookSpecificOutput", output)
        self.assertNotIn("decision", output)

    def assert_silent(self, result):
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual("", result.stdout.strip())

    def output_of(self, result):
        self.assertEqual(0, result.returncode, result.stderr)
        return json.loads(result.stdout)

    def assert_denied_by(self, result, reason_part):
        decision = self.output_of(result)["hookSpecificOutput"]
        self.assertEqual("PreToolUse", decision["hookEventName"])
        self.assertEqual("deny", decision["permissionDecision"])
        self.assertIn(reason_part, decision["permissionDecisionReason"])

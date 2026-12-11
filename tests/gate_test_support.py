"""Shared fixtures for the hook tests.

The suite runs under ``python3 -I``, which drops the working directory from ``sys.path``. ``load_module`` adds the
hooks directory and imports a module on first use, so a missing module fails each test on its own instead of breaking
test collection.

State is never built by hand: tests feed synthetic events through ``ledger_entries`` and ``state_from_entries``, or
record events with ``handle_record`` and let the handlers load them back from the ledger directory. No tool event
produces an ``unreview`` entry, because only the Stop hook closes a review; a test that needs one on its own takes it
from ``ledger_state.unreview_entry``.

Each test gets its own Claude config directory, with the engineering-writing plugin installed unless a test builds a
different one, so no test reads the real ``~/.claude``.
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
ENGINEERING_WRITING = "engineering-writing"
ENGINEERING_WRITING_SKILL = "engineering-writing:engineering-writing"
ENGINEERING_WRITING_PLUGIN_KEY = "engineering-writing@agent-plugin-marketplace"
OTHER_PLUGIN_KEY = "harness-gate@agent-plugin-marketplace"

SESSION_ID = "session-1"
OTHER_SESSION_ID = "session-2"
PROMPT_ID = "prompt-1"
OTHER_PROMPT_ID = "prompt-2"
THIRD_PROMPT_ID = "prompt-3"
REVIEW_TASK_ID = "a369198cc621db674"
OTHER_TASK_ID = "aa2d3f7cf890b57e2"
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


def background_review_response(agent_id=REVIEW_TASK_ID):
    """The Skill `tool_response` captured when `/code-review` forks into a background task in an interactive session."""
    return {
        "success": True,
        "commandName": "code-review",
        "status": "forked",
        "background": True,
        "agentId": agent_id,
        "result": "Running in the background as @code-review",
    }


def foreground_review_response(agent_id=None):
    """The Skill `tool_response` of a forked review that ran to completion inside the call, as in a headless run.

    The headless capture carries an `agentId`; pass none to get a response with no task id at all.
    """
    response = {"success": True, "commandName": "code-review", "status": "forked"}
    if agent_id is not None:
        response["agentId"] = agent_id
    response["result"] = "Reviewed at high effort."
    return response


def running_task(task_id=REVIEW_TASK_ID):
    """One item of a Stop event's `background_tasks`, as captured: a subagent that is still running."""
    return {
        "id": task_id,
        "type": "subagent",
        "status": "running",
        "description": "/code-review /work/project…",
        "agent_type": "general-purpose",
    }


def post_skill(name, actor=MAIN, prompt_id=PROMPT_ID, session_id=SESSION_ID, tool_response=None):
    event = tool_event("PostToolUse", "Skill", {"skill": name}, actor, prompt_id, session_id)
    if tool_response is not None:
        event["tool_response"] = tool_response
    return event


def post_background_review(agent_id=REVIEW_TASK_ID, actor=MAIN, prompt_id=PROMPT_ID, session_id=SESSION_ID):
    response = background_review_response(agent_id)
    return post_skill("code-review", actor, prompt_id, session_id, tool_response=response)


def post_engineering_writing(name=ENGINEERING_WRITING_SKILL, actor=MAIN, prompt_id=PROMPT_ID, session_id=SESSION_ID):
    """A Skill call to the engineering-writing skill, which must follow the latest review before its reply."""
    return post_skill(name, actor, prompt_id, session_id)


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


def stop_event(
    message, stop_hook_active=False, actor=MAIN, prompt_id=PROMPT_ID, session_id=SESSION_ID, background_tasks=None
):
    event = event_of(
        "Stop", actor, prompt_id, session_id, last_assistant_message=message, stop_hook_active=stop_hook_active
    )
    if background_tasks is not None:
        event["background_tasks"] = background_tasks
    return event


def installed_plugins_path(config_dir):
    return os.path.join(config_dir, "plugins", "installed_plugins.json")


def write_installed_plugins_text(config_dir, text):
    """Write `plugins/installed_plugins.json` under the config directory with exactly the given text."""
    path = installed_plugins_path(config_dir)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as plugins_file:
        plugins_file.write(text)
    return path


def installed_plugins_document(*plugin_keys):
    """The captured shape of `installed_plugins.json`: a version, and `plugins` keyed `<plugin>@<marketplace>`."""
    plugins = {
        key: [{"scope": "user", "installPath": "/plugins/cache/" + key.replace("@", "/"), "version": "1.0.0"}]
        for key in plugin_keys
    }
    return {"version": 2, "plugins": plugins}


def write_installed_plugins(config_dir, *plugin_keys):
    return write_installed_plugins_text(config_dir, json.dumps(installed_plugins_document(*plugin_keys)))


def write_standalone_skill(config_dir, skill_name):
    """Install a skill outside any plugin, as `skills/<name>/SKILL.md` under the config directory."""
    path = os.path.join(config_dir, "skills", skill_name, "SKILL.md")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as skill_file:
        skill_file.write("---\nname: " + skill_name + "\n---\n")
    return path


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
        self.config_dir = self.new_config_dir("claude-config")
        write_installed_plugins(self.config_dir, OTHER_PLUGIN_KEY, ENGINEERING_WRITING_PLUGIN_KEY)

    def new_config_dir(self, name):
        """An empty Claude config directory under the temporary working directory. The real one is never read."""
        config_dir = os.path.join(self.workdir, name)
        os.makedirs(config_dir)
        return config_dir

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

    def entries_after(self, *events):
        ledger_state = load_module("ledger_state")
        entries = []
        for event in events:
            entries.extend(ledger_state.ledger_entries(event))
        return entries

    def state_after(self, *events):
        return load_module("ledger_state").state_from_entries(self.entries_after(*events))

    def decide_read(self, event, after=()):
        state = self.state_after(*after)
        return load_module("read_gate").decide_read_gate(event, state, self.docs_root)

    def decide_shell(self, event, staged=()):
        return load_module("shell_guard").decide_shell_guard(event, staged_lookup_of(*staged))

    def decide_heading(self, event, after=(), engineering_writing_available=True):
        state = self.state_after(*after)
        return load_module("review_heading").decide_review_heading(event, state, engineering_writing_available)

    def record(self, *events):
        record = load_module("record")
        return [record.handle_record(event, self.ledger_root) for event in events]

    def reset_ledger(self):
        """Delete every ledger file, so the next recorded event starts a new ledger."""
        shutil.rmtree(self.ledger_root, ignore_errors=True)

    def handle_read(self, event):
        return load_module("read_gate").handle_read_gate(event, self.ledger_root, self.docs_root)

    def handle_shell(self, event, staged=()):
        return load_module("shell_guard").handle_shell_guard(event, staged_lookup_of(*staged))

    def handle_heading(self, event, config_dir=None):
        """Run the Stop handler against the temporary ledger and a config directory, by default one with
        engineering-writing installed."""
        chosen = self.config_dir if config_dir is None else config_dir
        return load_module("review_heading").handle_review_heading(event, self.ledger_root, chosen)

    def ledger_file(self, agent_key, session_id=SESSION_ID):
        return os.path.join(self.ledger_root, session_id, agent_key + ".jsonl")

    def ledger_entries_on_disk(self, agent_key, session_id=SESSION_ID):
        with open(self.ledger_file(agent_key, session_id)) as ledger:
            return [json.loads(line) for line in ledger.read().splitlines()]

    def make_read_only(self, path):
        """Remove the write permission from a file, or skip the test when this user can still write to it (root)."""
        os.chmod(path, 0o400)
        if os.access(path, os.W_OK):
            self.skipTest("file permissions do not stop this user from writing")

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

    def assert_stop_block_naming(self, output, *parts):
        """A Stop block whose reason names each of the parts, whichever of them is missing from the reply."""
        self.assertIsNotNone(output)
        self.assertEqual({"decision", "reason"}, set(output))
        self.assertEqual("block", output["decision"])
        for part in parts:
            self.assertIn(part, output["reason"])


class ScriptTestCase(GateTestCase):
    """Runs the real entry scripts as subprocesses, with TMPDIR pointed at the temporary working directory.

    CLAUDE_CONFIG_DIR points at the temporary config directory, which has engineering-writing installed, so no script
    reads the real one. The scripts start the way hooks.json starts them, as `python3 <script>`, with the interpreter's
    default path. The scripts import the shared modules that sit beside them, so tests that remove that default
    (`PYTHONSAFEPATH`) pass their own environment. `-B` keeps the interpreter from writing bytecode into the hooks
    directory.
    """

    def default_ledger_file(self, agent_key, session_id=SESSION_ID):
        return os.path.join(self.workdir, "llm-harness-gate", session_id, agent_key + ".jsonl")

    def script_env(self, config_dir=None):
        """The scripts' environment: TMPDIR and CLAUDE_CONFIG_DIR inside the temporary working directory."""
        chosen = self.config_dir if config_dir is None else config_dir
        return dict(os.environ, TMPDIR=self.workdir, CLAUDE_CONFIG_DIR=chosen)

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
        self.assertNotEqual("", result.stdout.strip(), "the script printed no warning")
        output = json.loads(result.stdout)
        self.assertTrue(output["systemMessage"])
        self.assertNotIn("hookSpecificOutput", output)
        self.assertNotIn("decision", output)

    def assert_silent(self, result):
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual("", result.stdout.strip())

    def assert_blocked_stop(self, result):
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertNotEqual("", result.stdout.strip(), "the script printed no block decision")
        output = json.loads(result.stdout)
        self.assertEqual("block", output["decision"])
        self.assertIn(HEADING, output["reason"])

    def output_of(self, result):
        self.assertEqual(0, result.returncode, result.stderr)
        return json.loads(result.stdout)

    def assert_denied_by(self, result, reason_part):
        decision = self.output_of(result)["hookSpecificOutput"]
        self.assertEqual("PreToolUse", decision["hookEventName"])
        self.assertEqual("deny", decision["permissionDecision"])
        self.assertIn(reason_part, decision["permissionDecisionReason"])

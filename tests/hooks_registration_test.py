"""Tests for `hooks/hooks.json`: it is the rule map, so each event and matcher must name exactly one script."""
import collections
import json
import os
import sys
import unittest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
if TESTS_DIR not in sys.path:
    sys.path.insert(0, TESTS_DIR)

import gate_test_support as support  # noqa: E402

HOOKS_JSON = os.path.join(support.HOOKS_DIR, "hooks.json")
COMMAND_TIMEOUT = 10
READ_GATE_MATCHER = "Edit|Write|MultiEdit|NotebookEdit|Agent|Skill|ExitPlanMode"

# (event, matcher or None for no matcher, script)
EXPECTED_ROUTES = (
    ("PostToolUse", "Read|Skill|ReportFindings", "record.py"),
    ("UserPromptExpansion", None, "record.py"),
    ("PreToolUse", READ_GATE_MATCHER, "read_gate.py"),
    ("PreToolUse", "Bash", "shell_guard.py"),
    ("Stop", None, "review_heading.py"),
)
EXPECTED_SCRIPTS = ("record.py", "read_gate.py", "shell_guard.py", "review_heading.py")

Registration = collections.namedtuple("Registration", ["event", "matcher", "type", "command", "timeout"])


def command_for(script):
    return 'python3 "${CLAUDE_PLUGIN_ROOT}/hooks/' + script + '"'


def load_config():
    with open(HOOKS_JSON) as config_file:
        return json.load(config_file)


def registrations_of_group(event, group):
    matcher = group.get("matcher")
    return [
        Registration(event, matcher, hook.get("type"), hook.get("command"), hook.get("timeout"))
        for hook in group["hooks"]
    ]


def registrations_of_event(event, groups):
    registrations = []
    for group in groups:
        registrations.extend(registrations_of_group(event, group))
    return registrations


def registrations_of(config):
    registrations = []
    for event, groups in config["hooks"].items():
        registrations.extend(registrations_of_event(event, groups))
    return registrations


def script_of(command):
    """The script file name inside a registered command, or the whole command when it has another shape."""
    prefix = command_for("")[:-1]
    if command.startswith(prefix) and command.endswith('"'):
        return command[len(prefix):-1]
    return command


def expected_registrations():
    return [
        Registration(event, matcher, "command", command_for(script), COMMAND_TIMEOUT)
        for event, matcher, script in EXPECTED_ROUTES
    ]


class HooksRegistrationTest(unittest.TestCase):
    def test_given_the_hook_config_when_read_then_it_registers_exactly_the_five_routes_with_the_exact_commands(self):
        # Given
        config = load_config()

        # When
        registrations = registrations_of(config)

        # Then
        self.assertCountEqual(expected_registrations(), registrations)

    def test_given_the_hook_config_when_read_then_each_event_and_matcher_names_the_expected_script(self):
        # Given
        config = load_config()

        # When
        routes = [(r.event, r.matcher, script_of(r.command)) for r in registrations_of(config)]

        # Then
        self.assertCountEqual(EXPECTED_ROUTES, routes)

    def test_given_the_hook_config_when_read_then_no_hook_beyond_the_five_is_registered(self):
        # Given
        config = load_config()

        # When
        registrations = registrations_of(config)

        # Then
        self.assertEqual(len(EXPECTED_ROUTES), len(registrations))
        self.assertEqual([], [r for r in registrations if script_of(r.command) not in EXPECTED_SCRIPTS])

    def test_given_the_registered_and_expected_scripts_when_looked_up_then_every_file_exists_in_hooks(self):
        # Given the scripts the table names and the scripts the config references
        referenced = [script_of(r.command) for r in registrations_of(load_config())]

        for script in sorted(set(EXPECTED_SCRIPTS) | set(referenced)):
            with self.subTest(script=script):
                # When
                path = support.script_path(script)

                # Then
                self.assertTrue(os.path.isfile(path), path)

    def test_given_the_split_when_the_hooks_directory_is_listed_then_the_combined_script_is_gone(self):
        # Given
        combined_script = support.script_path("harness_gate.py")

        # When
        exists = os.path.exists(combined_script)

        # Then
        self.assertFalse(exists)


if __name__ == "__main__":
    unittest.main()

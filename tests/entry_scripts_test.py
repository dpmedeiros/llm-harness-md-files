"""Tests for the shell guard entry script, run as subprocesses with TMPDIR in a temporary directory."""
import json
import os
import subprocess
import sys
import unittest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
if TESTS_DIR not in sys.path:
    sys.path.insert(0, TESTS_DIR)

import gate_test_support as support  # noqa: E402

ENTRY_SCRIPTS = ("shell_guard.py",)
UNUSABLE_STDIN = ("{not json", "", "[1, 2]")


class MalformedStdinTest(support.ScriptTestCase):
    def assert_fails_open_on_unusable_stdin(self, script_name):
        for stdin_text in UNUSABLE_STDIN:
            with self.subTest(script=script_name, stdin_text=stdin_text):
                # When
                result = self.run_script(script_name, stdin_text)

                # Then
                self.assert_failed_open(result)

    def test_given_unusable_stdin_when_shell_guard_runs_then_it_exits_zero_with_a_system_message_and_allows(self):
        self.assert_fails_open_on_unusable_stdin("shell_guard.py")


class ImportTest(unittest.TestCase):
    def import_script(self, script_name):
        module_name = os.path.splitext(script_name)[0]
        support.load_module(module_name)
        code = "import sys; sys.path.insert(0, sys.argv[1]); import " + module_name
        return subprocess.run(
            [sys.executable, "-I", "-B", "-c", code, support.HOOKS_DIR],
            input="",
            capture_output=True,
            text=True,
            timeout=30,
        )

    def test_given_each_entry_script_when_it_is_imported_then_it_prints_nothing_and_runs_no_hook(self):
        for script_name in ENTRY_SCRIPTS:
            with self.subTest(script=script_name):
                # When
                result = self.import_script(script_name)

                # Then
                self.assertEqual(0, result.returncode, result.stderr)
                self.assertEqual("", result.stdout)


class ScriptOutputTest(support.ScriptTestCase):
    def test_given_a_javap_command_on_stdin_when_shell_guard_runs_then_it_prints_a_deny_decision(self):
        # Given
        event = support.pre_bash("javap -c Foo")

        # When
        result = self.run_script_on("shell_guard.py", event)

        # Then
        self.assert_denied_by(result, "sources jar")

    def test_given_a_harmless_command_on_stdin_when_shell_guard_runs_then_it_prints_nothing(self):
        # Given
        event = support.pre_bash("ls -l")

        # When
        result = self.run_script_on("shell_guard.py", event)

        # Then
        self.assert_silent(result)

    def test_given_a_javap_command_on_stdin_when_shell_guard_runs_then_it_creates_no_ledger(self):
        # Given
        event = support.pre_bash("javap -c Foo")

        # When
        self.run_script_on("shell_guard.py", event)

        # Then
        self.assertFalse(os.path.exists(os.path.join(self.workdir, "llm-harness-gate")))


class SafePathTest(support.ScriptTestCase):
    """The scripts must start when the interpreter leaves their directory off `sys.path`.

    `PYTHONSAFEPATH=1` does that from Python 3.11 on; earlier interpreters ignore it, so these tests also pass there.
    """

    def safe_path_env(self):
        env = self.script_env()
        # An inherited PYTHONPATH that names the hooks directory would hide a script that cannot find its modules.
        env.pop("PYTHONPATH", None)
        env["PYTHONSAFEPATH"] = "1"
        return env

    def run_without_script_directory(self, script_name, stdin_text):
        return self.run_script(script_name, stdin_text, env=self.safe_path_env())

    def run_event_without_script_directory(self, script_name, event):
        return self.run_without_script_directory(script_name, json.dumps(event))

    def test_given_no_script_directory_on_the_path_when_shell_guard_gets_javap_then_it_prints_a_deny(self):
        # Given
        event = support.pre_bash("javap -c Foo")

        # When
        result = self.run_event_without_script_directory("shell_guard.py", event)

        # Then
        self.assert_denied_by(result, "sources jar")

    def assert_fails_open_without_script_directory(self, script_name):
        for stdin_text in UNUSABLE_STDIN:
            with self.subTest(script=script_name, stdin_text=stdin_text):
                # When
                result = self.run_without_script_directory(script_name, stdin_text)

                # Then
                self.assert_failed_open(result)

    def test_given_no_script_directory_on_the_path_when_shell_guard_gets_unusable_stdin_then_it_fails_open(self):
        self.assert_fails_open_without_script_directory("shell_guard.py")

if __name__ == "__main__":
    unittest.main()

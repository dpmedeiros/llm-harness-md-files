"""Tests for `shell_guard`: the javap rule and `handle_shell_guard`, which needs no ledger."""
import os
import sys
import tempfile
import unittest
from unittest import mock

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
if TESTS_DIR not in sys.path:
    sys.path.insert(0, TESTS_DIR)

import gate_test_support as support  # noqa: E402

JAVA_FILE = "/work/project/src/Service.java"

JAVAP_COMMANDS = (
    "javap Foo",
    "javap -c Foo",
    "/usr/bin/javap Foo",
    "cd lib && javap Foo",
    "cd /tmp && javap Foo",
    "echo done; javap Foo",
    "ls | javap Foo",
    "ls | javap",
    "sudo javap Foo",
    "FOO=1 javap Foo",
    "JAVA_HOME=/opt/jdk javap Foo",
    "echo \"a;b\" && javap Foo",
    "cat <<EOF\nnotes\nEOF\njavap Foo",
)

NON_JAVAP_COMMANDS = (
    "grep javap notes.txt",
    'echo "javap"',
    "ls javap-notes",
    "echo javap",
    "git log --grep javap",
    "cat <<EOF\njavap Foo\nEOF\n",
    "cat /usr/bin/javap",
)

CONTINUED_JAVAP_COMMAND = "cd x && \\\n javap Foo"
COMMIT_MESSAGE_WITH_QUOTE_IN_HEREDOC = "git commit -m \"$(cat <<'EOF'\nA 12\" pipe\njavap is denied\nEOF\n)\""

COMMENT_WITH_APOSTROPHE_THEN_JAVAP = "# check the file's contents\nls\njavap X"
COMMENT_HIDING_JAVAP = "ls # note; javap"
HASH_INSIDE_A_WORD_THEN_JAVAP = "echo foo#bar; javap X"

class JavapRuleTest(support.GateTestCase):
    def test_given_javap_as_a_command_word_when_decided_then_it_is_denied_with_the_sources_jar_hint(self):
        for command in JAVAP_COMMANDS:
            with self.subTest(command=command):
                # Given
                event = support.pre_bash(command)

                # When
                decision = self.decide_shell(event)

                # Then
                self.assert_decision(decision, "deny")
                self.assertIn("sources jar", decision.reason)

    def test_given_commands_that_only_mention_javap_when_decided_then_there_is_no_opinion(self):
        for command in NON_JAVAP_COMMANDS:
            with self.subTest(command=command):
                # Given
                event = support.pre_bash(command)

                # When
                decision = self.decide_shell(event)

                # Then
                self.assertIsNone(decision)

    def test_given_a_subagent_when_it_runs_javap_then_it_is_denied(self):
        # Given
        event = support.pre_bash("javap -c Foo", actor=support.SUBAGENT)

        # When
        decision = self.decide_shell(event)

        # Then
        self.assert_decision(decision, "deny")


class LineContinuationTest(support.GateTestCase):
    def test_given_a_line_continuation_before_javap_when_decided_then_it_is_denied_with_the_sources_jar_hint(self):
        # Given
        event = support.pre_bash(CONTINUED_JAVAP_COMMAND)

        # When
        decision = self.decide_shell(event)

        # Then
        self.assert_decision(decision, "deny")
        self.assertIn("sources jar", decision.reason)

class HeredocInCommandSubstitutionTest(support.GateTestCase):
    def test_given_a_quote_inside_a_nested_heredoc_when_checked_then_the_message_text_is_ignored(self):
        # Given
        event = support.pre_bash(COMMIT_MESSAGE_WITH_QUOTE_IN_HEREDOC)

        # When
        decision = self.decide_shell(event)

        # Then
        self.assertIsNone(decision)

class CommentTest(support.GateTestCase):
    def test_given_an_apostrophe_in_a_comment_when_javap_follows_on_a_later_line_then_it_is_denied(self):
        # Given
        event = support.pre_bash(COMMENT_WITH_APOSTROPHE_THEN_JAVAP)

        # When
        decision = self.decide_shell(event)

        # Then
        self.assert_decision(decision, "deny")
        self.assertIn("sources jar", decision.reason)

    def test_given_javap_after_a_hash_that_starts_a_word_when_decided_then_there_is_no_opinion(self):
        # Given
        event = support.pre_bash(COMMENT_HIDING_JAVAP)

        # When
        decision = self.decide_shell(event)

        # Then
        self.assertIsNone(decision)

    def test_given_a_hash_inside_a_word_when_javap_follows_then_the_rest_of_the_command_is_still_checked(self):
        # Given
        event = support.pre_bash(HASH_INSIDE_A_WORD_THEN_JAVAP)

        # When
        decision = self.decide_shell(event)

        # Then
        self.assert_decision(decision, "deny")
        self.assertIn("sources jar", decision.reason)


class RedirectionTest(support.GateTestCase):
    def test_given_a_redirection_target_named_javap_when_decided_then_there_is_no_opinion(self):
        # Given
        event = support.pre_bash("ls &>/some/javap")

        # When
        decision = self.decide_shell(event)

        # Then
        self.assertIsNone(decision)


class HandleShellGuardTest(support.GateTestCase):
    def handle_without_a_temp_directory_footprint(self, event):
        """Handle the event with the temp directory pointed at an empty folder; return the output and what it holds."""
        sandbox = os.path.join(self.workdir, "sandbox")
        os.makedirs(sandbox)
        with mock.patch.object(tempfile, "tempdir", sandbox):
            output = self.handle_shell(event)
        return output, os.listdir(sandbox)

    def test_given_javap_when_handled_then_the_output_is_a_pre_tool_use_deny_with_the_sources_jar_hint(self):
        # Given
        event = support.pre_bash("javap -c Foo")

        # When
        output = self.handle_shell(event)

        # Then
        self.assert_pre_tool_use_output(output, "deny")
        self.assertIn("sources jar", output["hookSpecificOutput"]["permissionDecisionReason"])

    def test_given_a_harmless_command_when_handled_then_nothing_is_returned(self):
        # Given
        event = support.pre_bash("ls -l")

        # When
        output = self.handle_shell(event)

        # Then
        self.assertIsNone(output)

    def test_given_events_for_other_tools_when_handled_then_they_are_ignored(self):
        # Given an edit, an agent dispatch, a skill call and a plan exit, none of them a Bash call
        events = (
            support.pre_edit(JAVA_FILE),
            support.pre_agent("general-purpose"),
            support.pre_skill("code-review"),
            support.pre_exit_plan_mode(),
        )
        for event in events:
            with self.subTest(tool_name=event["tool_name"]):
                # When
                output = self.handle_shell(event)

                # Then
                self.assertIsNone(output)

    def test_given_no_ledger_and_no_docs_root_when_javap_is_handled_then_it_is_denied_and_nothing_is_written(self):
        # Given
        event = support.pre_bash("javap -c Foo")

        # When
        output, created = self.handle_without_a_temp_directory_footprint(event)

        # Then
        self.assert_pre_tool_use_output(output, "deny")
        self.assertEqual([], created)

if __name__ == "__main__":
    unittest.main()

"""Edge-case tests for the harness gate: shell line continuations, heredocs inside command substitutions, comments,
redirections and notebook edits, plus the javap behavior a rewrite of the command parser must keep."""
import os
import sys
import unittest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
if TESTS_DIR not in sys.path:
    sys.path.insert(0, TESTS_DIR)

import harness_gate_support as support  # noqa: E402

ADDED_SCRIPT = ("A", "src/app.py")
MODIFIED_NOTES = ("M", "docs/notes.md")

NOTEBOOK_PATH = "analysis.ipynb"
NOTEBOOK_GUIDES = ("CODE_STYLE.md", "CLEAN_ARCHITECTURE.md")
LANGUAGE_GUIDE_STEMS = ("javascript", "python", "java", "kotlin", "shell", "go", "rust")

CONTINUED_JAVAP_COMMAND = "cd x && \\\n javap Foo"
CONTINUED_COMMIT_COMMANDS = (
    "git add . && \\\n git commit -m x",
    "git \\\n commit -m x",
)

COMMIT_MESSAGE_WITH_QUOTE_IN_HEREDOC = "git commit -m \"$(cat <<'EOF'\nA 12\" pipe\njavap is denied\nEOF\n)\""

COMMENT_WITH_APOSTROPHE_THEN_JAVAP = "# check the file's contents\nls\njavap X"
COMMENT_HIDING_JAVAP = "ls # note; javap"
HASH_INSIDE_A_WORD_THEN_JAVAP = "echo foo#bar; javap X"

JAVAP_COMMANDS = (
    "javap Foo",
    "sudo javap Foo",
    "FOO=1 javap Foo",
    "/usr/bin/javap Foo",
    "cd /tmp && javap Foo",
    "ls | javap",
)

NON_JAVAP_COMMANDS = (
    "grep javap notes.txt",
    'echo "javap"',
    "ls javap-notes",
)


def command_words_of(segments):
    return [segment[0] for segment in segments]


class ShellEdgeTestCase(support.GateTestCase):
    def segments_of(self, command):
        segments = support.load_gate().bash_segments(command)
        return [segment for segment in segments if segment]


class LineContinuationTest(ShellEdgeTestCase):
    def test_given_a_line_continuation_before_javap_when_segmented_then_javap_is_the_command_word_of_a_segment(self):
        # Given
        command = CONTINUED_JAVAP_COMMAND

        # When
        segments = self.segments_of(command)

        # Then
        self.assertEqual(["cd", "javap"], command_words_of(segments))

    def test_given_a_line_continuation_inside_a_git_command_when_segmented_then_the_words_join_into_one_segment(self):
        # Given
        command = "git \\\n commit -m x"

        # When
        segments = self.segments_of(command)

        # Then
        self.assertEqual([["git", "commit", "-m", "x"]], segments)

    def test_given_a_line_continuation_before_javap_when_decided_then_it_is_denied_with_the_sources_jar_hint(self):
        # Given
        event = support.pre_bash(CONTINUED_JAVAP_COMMAND)

        # When
        decision = self.decide_pre(event)

        # Then
        self.assert_decision(decision, "deny")
        self.assertIn("sources jar", decision.reason)

    def test_given_a_line_continuation_in_a_commit_when_a_new_script_is_staged_then_it_asks(self):
        for command in CONTINUED_COMMIT_COMMANDS:
            with self.subTest(command=command):
                # Given
                event = support.pre_bash(command)

                # When
                decision = self.decide_pre(event, staged=[ADDED_SCRIPT])

                # Then
                self.assert_decision(decision, "ask")


class HeredocInCommandSubstitutionTest(ShellEdgeTestCase):
    def test_given_a_quote_inside_a_nested_heredoc_when_only_docs_are_staged_then_the_message_text_is_not_denied(self):
        # Given
        event = support.pre_bash(COMMIT_MESSAGE_WITH_QUOTE_IN_HEREDOC)

        # When
        decision = self.decide_pre(event, staged=[MODIFIED_NOTES])

        # Then
        self.assertIsNone(decision)

    def test_given_a_quote_inside_a_nested_heredoc_when_a_new_script_is_staged_then_it_asks_instead_of_denying(self):
        # Given
        event = support.pre_bash(COMMIT_MESSAGE_WITH_QUOTE_IN_HEREDOC)

        # When
        decision = self.decide_pre(event, staged=[ADDED_SCRIPT])

        # Then
        self.assert_decision(decision, "ask")
        self.assertNotIn("sources jar", decision.reason)


class CommentTest(ShellEdgeTestCase):
    def test_given_an_apostrophe_in_a_comment_when_javap_follows_on_a_later_line_then_it_is_denied(self):
        # Given
        event = support.pre_bash(COMMENT_WITH_APOSTROPHE_THEN_JAVAP)

        # When
        decision = self.decide_pre(event)

        # Then
        self.assert_decision(decision, "deny")
        self.assertIn("sources jar", decision.reason)

    def test_given_javap_after_a_hash_that_starts_a_word_when_segmented_then_it_is_comment_text_not_a_command(self):
        # Given
        command = COMMENT_HIDING_JAVAP

        # When
        segments = self.segments_of(command)

        # Then
        self.assertEqual([["ls"]], segments)

    def test_given_javap_after_a_hash_that_starts_a_word_when_decided_then_there_is_no_opinion(self):
        # Given
        event = support.pre_bash(COMMENT_HIDING_JAVAP)

        # When
        decision = self.decide_pre(event)

        # Then
        self.assertIsNone(decision)

    def test_given_a_hash_inside_a_word_when_segmented_then_the_word_is_kept_whole(self):
        # Given
        command = "echo foo#bar"

        # When
        segments = self.segments_of(command)

        # Then
        self.assertEqual([["echo", "foo#bar"]], segments)

    def test_given_a_hash_inside_a_word_when_javap_follows_then_the_rest_of_the_command_is_still_checked(self):
        # Given
        event = support.pre_bash(HASH_INSIDE_A_WORD_THEN_JAVAP)

        # When
        decision = self.decide_pre(event)

        # Then
        self.assert_decision(decision, "deny")
        self.assertIn("sources jar", decision.reason)


class RedirectionTest(ShellEdgeTestCase):
    def test_given_an_ampersand_redirection_when_segmented_then_it_does_not_start_a_new_segment(self):
        # Given
        command = "x &>/dev/null"

        # When
        segments = self.segments_of(command)

        # Then
        self.assertEqual(1, len(segments))
        self.assertEqual("x", segments[0][0])

    def test_given_a_stderr_to_stdout_redirection_when_piped_then_only_the_two_commands_are_segments(self):
        # Given
        command = "ls 2>&1 | grep a"

        # When
        segments = self.segments_of(command)

        # Then
        self.assertEqual(["ls", "grep"], command_words_of(segments))

    def test_given_a_redirection_target_named_javap_when_decided_then_there_is_no_opinion(self):
        # Given
        event = support.pre_bash("ls &>/some/javap")

        # When
        decision = self.decide_pre(event)

        # Then
        self.assertIsNone(decision)


class NotebookEditTest(ShellEdgeTestCase):
    def language_guide_files(self):
        return ["code-style/" + stem + ".md" for stem in LANGUAGE_GUIDE_STEMS]

    def add_language_guides(self):
        for relative in self.language_guide_files():
            self.add_docs_file(relative)

    def test_given_a_notebook_edit_on_the_main_thread_when_the_guides_were_read_then_it_asks_to_delegate(self):
        # Given every language guide exists but only the two general guides were read
        self.add_language_guides()
        reads = self.docs_reads(*NOTEBOOK_GUIDES)
        event = support.pre_edit(NOTEBOOK_PATH, tool_name="NotebookEdit")

        # When
        decision = self.decide_pre(event, after=reads)

        # Then
        self.assert_decision(decision, "ask")

    def test_given_a_notebook_edit_by_a_subagent_when_no_guide_was_read_then_it_is_denied_naming_both_guides(self):
        # Given every language guide exists and none was read
        self.add_language_guides()
        event = support.pre_edit(NOTEBOOK_PATH, tool_name="NotebookEdit", actor=support.SUBAGENT)

        # When
        decision = self.decide_pre(event)

        # Then
        self.assert_denied_naming(decision, *self.docs_paths(*NOTEBOOK_GUIDES))
        self.assert_reason_omits(decision, *self.docs_paths(*self.language_guide_files()))

    def test_given_a_notebook_edit_by_a_subagent_when_the_guides_were_read_then_it_is_allowed(self):
        # Given every language guide exists but only the two general guides were read
        self.add_language_guides()
        reads = self.docs_reads(*NOTEBOOK_GUIDES, actor=support.SUBAGENT)
        event = support.pre_edit(NOTEBOOK_PATH, tool_name="NotebookEdit", actor=support.SUBAGENT)

        # When
        decision = self.decide_pre(event, after=reads)

        # Then
        self.assertIsNone(decision)


class JavapRuleStabilityTest(ShellEdgeTestCase):
    def test_given_javap_as_a_command_word_when_decided_then_it_is_denied_with_the_sources_jar_hint(self):
        for command in JAVAP_COMMANDS:
            with self.subTest(command=command):
                # Given
                event = support.pre_bash(command)

                # When
                decision = self.decide_pre(event)

                # Then
                self.assert_decision(decision, "deny")
                self.assertIn("sources jar", decision.reason)

    def test_given_commands_that_only_mention_javap_when_decided_then_there_is_no_opinion(self):
        for command in NON_JAVAP_COMMANDS:
            with self.subTest(command=command):
                # Given
                event = support.pre_bash(command)

                # When
                decision = self.decide_pre(event)

                # Then
                self.assertIsNone(decision)


if __name__ == "__main__":
    unittest.main()

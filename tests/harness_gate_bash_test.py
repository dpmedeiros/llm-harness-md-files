"""Tests for the Bash handling of the harness gate: command parsing, the javap rule and the git commit rule."""
import itertools
import os
import sys
import unittest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
if TESTS_DIR not in sys.path:
    sys.path.insert(0, TESTS_DIR)

import harness_gate_support as support  # noqa: E402

SEPARATORS = (";", "|", "&", "&&", "||", "\n")

HEREDOC_COMMANDS = (
    "cat <<EOF\nbodyword one\nEOF\nls -l",
    "cat <<-EOF\n\tbodyword one\n\tEOF\nls -l",
    "cat <<'EOF'\nbodyword one; bodyword two && bodyword three\nEOF\nls -l",
    'cat <<"EOF"\nbodyword one | bodyword two\nEOF\nls -l',
    "cat <<END_OF_TEXT\nbodyword one\nEND_OF_TEXT\nls -l",
)

PREFIXED_COMMANDS = (
    ("sudo javap Foo", [["javap", "Foo"]]),
    ("env javap Foo", [["javap", "Foo"]]),
    ("FOO=bar javap Foo", [["javap", "Foo"]]),
    ("FOO=bar BAZ=1 javap Foo", [["javap", "Foo"]]),
    ("command javap Foo", [["javap", "Foo"]]),
    ("/usr/bin/javap Foo", [["javap", "Foo"]]),
    ("sudo env FOO=1 command /usr/bin/javap -c Foo", [["javap", "-c", "Foo"]]),
)

JAVAP_COMMANDS = (
    "javap -c Foo",
    "/usr/bin/javap Foo",
    "cd lib && javap Foo",
    "echo done; javap Foo",
    "ls | javap Foo",
    "sudo javap Foo",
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

ADDED_SCRIPT = ("A", "src/app.py")

COMMIT_COMMANDS = (
    'git commit -m "msg"',
    "git -C /work/project commit -m msg",
    "git -c user.name=tester commit -m msg",
    "git -C /work/project -c core.editor=true commit",
    "cd /work/project && git commit -m msg",
    "git add -A; git commit -m msg",
    "/usr/bin/git commit -m msg",
    "sudo git commit -m msg",
)

NOT_COMMIT_COMMANDS = (
    "git status",
    "git add -A",
    "git push origin main",
    "git log --oneline",
    "git commit-graph write",
    'echo "git commit"',
    "grep commit notes.txt",
)

STAGED_TEST_FILES = (
    ("A", "tests/app_check.py"),
    ("A", "test/app_check.py"),
    ("M", "tests/app_check.py"),
    ("A", "src/test_app.py"),
    ("A", "src/app_test.py"),
    ("A", "src/app.test.js"),
    ("A", "src/app.spec.ts"),
    ("A", "src/AppTest.java"),
    ("A", "src/AppTests.java"),
    ("M", "src/AppTest.java"),
)

STAGED_ADDED_TEST_FILES_ONLY = (
    ("A", "tests/app_check.py"),
    ("A", "tests/fixtures/run.sh"),
    ("A", "src/test_app.py"),
    ("A", "src/app_test.py"),
    ("A", "src/app.test.js"),
    ("A", "src/app.spec.ts"),
    ("A", "src/AppTest.java"),
    ("A", "src/AppTests.java"),
)

NON_CODE_ADDITIONS = (
    ("A", "docs/guide.md"),
    ("A", "config/app.json"),
    ("A", "ci/pipeline.yml"),
    ("A", "pyproject.toml"),
    ("A", "notes.txt"),
)

TEST_LOOKALIKE_SCRIPTS = (
    ("A", "src/testament.py"),
    ("A", "src/protests/run.sh"),
    ("A", "src/tester/run.sh"),
)


def words_of(segments):
    return list(itertools.chain.from_iterable(segments))


class BashSegmentsTest(support.GateTestCase):
    def segments_of(self, command):
        segments = support.load_gate().bash_segments(command)
        return [segment for segment in segments if segment]

    def test_given_two_commands_joined_by_each_separator_when_segmented_then_each_command_is_its_own_segment(self):
        for separator in SEPARATORS:
            with self.subTest(separator=separator):
                # Given
                command = "first one" + separator + "second two"

                # When
                segments = self.segments_of(command)

                # Then
                self.assertEqual([["first", "one"], ["second", "two"]], segments)

    def test_given_separators_inside_quotes_when_segmented_then_the_quoted_words_stay_whole(self):
        # Given
        command = "echo \"a;b\" 'c|d && e' \"it's; fine\" 'say \"hi\" & bye'"

        # When
        segments = self.segments_of(command)

        # Then
        self.assertEqual([["echo", "a;b", "c|d && e", "it's; fine", 'say "hi" & bye']], segments)

    def test_given_quoted_words_with_spaces_when_segmented_then_each_is_one_word_without_quotes(self):
        # Given
        command = "echo \"hello world\" 'x y'"

        # When
        segments = self.segments_of(command)

        # Then
        self.assertEqual([["echo", "hello world", "x y"]], segments)

    def test_given_heredoc_forms_when_segmented_then_body_words_are_dropped_and_later_commands_survive(self):
        # Given each heredoc form
        for command in HEREDOC_COMMANDS:
            with self.subTest(command=command):
                # When
                segments = self.segments_of(command)

                # Then
                self.assertIn("cat", [segment[0] for segment in segments])
                self.assertNotIn("bodyword", words_of(segments))
                self.assertIn(["ls", "-l"], segments)

    def test_given_leading_prefixes_and_a_full_path_when_segmented_then_the_command_word_is_a_bare_name(self):
        # Given each prefixed command
        for command, expected in PREFIXED_COMMANDS:
            with self.subTest(command=command):
                # When
                segments = self.segments_of(command)

                # Then
                self.assertEqual(expected, segments)

    def test_given_prefix_words_after_the_command_word_when_segmented_then_they_are_kept_as_arguments(self):
        # Given
        command = "echo sudo FOO=bar /usr/bin/javap"

        # When
        segments = self.segments_of(command)

        # Then
        self.assertEqual([["echo", "sudo", "FOO=bar", "/usr/bin/javap"]], segments)

    def test_given_an_empty_command_when_segmented_then_there_are_no_words(self):
        # Given
        command = ""

        # When
        segments = self.segments_of(command)

        # Then
        self.assertEqual([], segments)

    def test_given_trailing_separators_when_segmented_then_no_extra_words_appear(self):
        # Given
        command = "ls -l;\n"

        # When
        segments = self.segments_of(command)

        # Then
        self.assertEqual([["ls", "-l"]], segments)


class JavapGateTest(support.GateTestCase):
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

    def test_given_every_guide_was_read_when_javap_is_run_then_it_is_still_denied(self):
        # Given
        reads = self.docs_reads("CODE_STYLE.md", "CLEAN_ARCHITECTURE.md", "CLEAN_CODE.md")
        event = support.pre_bash("javap -c Foo")

        # When
        decision = self.decide_pre(event, after=reads)

        # Then
        self.assert_decision(decision, "deny")

    def test_given_a_subagent_when_it_runs_javap_then_it_is_denied(self):
        # Given
        event = support.pre_bash("javap -c Foo", actor=support.SUBAGENT)

        # When
        decision = self.decide_pre(event)

        # Then
        self.assert_decision(decision, "deny")


class GitCommitGateTest(support.GateTestCase):
    def test_given_a_staged_new_script_without_a_test_when_committing_then_it_asks(self):
        for command in COMMIT_COMMANDS:
            with self.subTest(command=command):
                # Given
                event = support.pre_bash(command)

                # When
                decision = self.decide_pre(event, staged=[ADDED_SCRIPT])

                # Then
                self.assert_decision(decision, "ask")

    def test_given_a_staged_new_script_and_a_staged_test_file_when_committing_then_there_is_no_opinion(self):
        for test_file in STAGED_TEST_FILES:
            with self.subTest(test_file=test_file):
                # Given
                event = support.pre_bash('git commit -m "msg"')

                # When
                decision = self.decide_pre(event, staged=[ADDED_SCRIPT, test_file])

                # Then
                self.assertIsNone(decision)

    def test_given_only_added_test_files_when_committing_then_they_are_not_treated_as_scripts(self):
        for staged_file in STAGED_ADDED_TEST_FILES_ONLY:
            with self.subTest(staged_file=staged_file):
                # Given
                event = support.pre_bash('git commit -m "msg"')

                # When
                decision = self.decide_pre(event, staged=[staged_file])

                # Then
                self.assertIsNone(decision)

    def test_given_only_a_modified_script_when_committing_then_there_is_no_opinion(self):
        # Given
        event = support.pre_bash('git commit -m "msg"')

        # When
        decision = self.decide_pre(event, staged=[("M", "src/app.py")])

        # Then
        self.assertIsNone(decision)

    def test_given_only_new_non_code_files_when_committing_then_there_is_no_opinion(self):
        for staged_file in NON_CODE_ADDITIONS:
            with self.subTest(staged_file=staged_file):
                # Given
                event = support.pre_bash('git commit -m "msg"')

                # When
                decision = self.decide_pre(event, staged=[staged_file])

                # Then
                self.assertIsNone(decision)

    def test_given_nothing_staged_when_committing_then_there_is_no_opinion(self):
        # Given
        event = support.pre_bash('git commit -m "msg"')

        # When
        decision = self.decide_pre(event, staged=[])

        # Then
        self.assertIsNone(decision)

    def test_given_a_staged_new_script_when_the_command_is_not_a_commit_then_there_is_no_opinion(self):
        for command in NOT_COMMIT_COMMANDS:
            with self.subTest(command=command):
                # Given
                event = support.pre_bash(command)

                # When
                decision = self.decide_pre(event, staged=[ADDED_SCRIPT])

                # Then
                self.assertIsNone(decision)

    def test_given_new_scripts_with_test_like_names_that_are_not_tests_when_committing_then_it_asks(self):
        for staged_file in TEST_LOOKALIKE_SCRIPTS:
            with self.subTest(staged_file=staged_file):
                # Given
                event = support.pre_bash('git commit -m "msg"')

                # When
                decision = self.decide_pre(event, staged=[staged_file])

                # Then
                self.assert_decision(decision, "ask")

    def test_given_a_commit_message_passed_as_a_heredoc_when_a_new_script_is_staged_then_it_asks(self):
        # Given
        command = "git commit -m \"$(cat <<'EOF'\nAdd script; with && punctuation\n\nBody line\nEOF\n)\""
        event = support.pre_bash(command)

        # When
        decision = self.decide_pre(event, staged=[ADDED_SCRIPT])

        # Then
        self.assert_decision(decision, "ask")

    def test_given_a_subagent_with_a_staged_new_script_when_committing_then_it_asks(self):
        # Given
        event = support.pre_bash('git commit -m "msg"', actor=support.SUBAGENT)

        # When
        decision = self.decide_pre(event, staged=[ADDED_SCRIPT])

        # Then
        self.assert_decision(decision, "ask")


if __name__ == "__main__":
    unittest.main()

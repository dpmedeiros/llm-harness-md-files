"""Keeps the sources jar command in AGENTS.md and in the javap deny reason of `shell_guard` from drifting apart."""
import os
import re
import sys
import unittest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
if TESTS_DIR not in sys.path:
    sys.path.insert(0, TESTS_DIR)

import gate_test_support as support  # noqa: E402

AGENTS_MD_PATH = os.path.join(support.REPO_ROOT, "AGENTS.md")
JAVAP_COMMAND_LINE = "javap Foo"
SOURCES_JAR_COMMAND = re.compile(r"\bmvn\s+dependency:get\s+\S+?:jar:sources\b")


def read_agents_md():
    with open(AGENTS_MD_PATH, encoding="utf-8") as agents_file:
        return agents_file.read()


def sources_jar_commands(text):
    """Every `mvn dependency:get ...:jar:sources` command in the text, with each run of whitespace made one space."""
    return [" ".join(command.split()) for command in SOURCES_JAR_COMMAND.findall(text)]


class JavapCommandSyncTest(support.GateTestCase):
    def test_given_agents_md_and_the_javap_deny_reason_when_their_sources_jar_commands_are_read_then_they_match(self):
        # Given
        agents_md = read_agents_md()
        deny_reason = self.decide_shell(support.pre_bash(JAVAP_COMMAND_LINE)).reason

        # When
        agents_commands = sources_jar_commands(agents_md)
        reason_commands = sources_jar_commands(deny_reason)

        # Then
        self.assertEqual(1, len(agents_commands), "AGENTS.md needs exactly one command, has %r" % agents_commands)
        self.assertEqual(
            1,
            len(reason_commands),
            "the javap deny reason in shell_guard.py needs exactly one command, has %r" % reason_commands,
        )
        self.assertEqual(agents_commands[0], reason_commands[0])


if __name__ == "__main__":
    unittest.main()

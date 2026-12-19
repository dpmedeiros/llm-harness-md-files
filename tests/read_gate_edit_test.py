"""Tests for `read_gate` on instruction-file edits.

`decide_read_gate` pins the authoring prerequisite. File classification is tested separately.
"""
import os
import sys
import unittest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
if TESTS_DIR not in sys.path:
    sys.path.insert(0, TESTS_DIR)

import gate_test_support as support  # noqa: E402

JAVA_FILE = "/work/project/src/Service.java"
PYTHON_FILE = "/work/project/tools/build.py"
MARKDOWN_FILE = "/work/project/docs/notes.md"
SKILL_FILE = "/work/project/skills/review/SKILL.md"
LOOSE_SKILL_FILE = "/work/project/plugins/review/SKILL.md"
SKILL_REFERENCE_FILE = "/work/project/skills/review/references/checklist.md"
SKILL_SCRIPT_FILE = "/work/project/skills/review/scripts/check.py"
SKILLS_INDEX_FILE = "/work/project/skills/README.md"
AGENTS_FILE = "/work/project/AGENTS.md"
AGENT_DEFINITION_FILE = "/work/project/plugins/review/agents/reviewer.md"

SKILL_FILES = (SKILL_FILE, LOOSE_SKILL_FILE, SKILL_REFERENCE_FILE, SKILL_SCRIPT_FILE)
NON_SKILL_FILES = (SKILLS_INDEX_FILE, MARKDOWN_FILE, JAVA_FILE)
OTHER_INSTRUCTION_FILES = (
    AGENTS_FILE,
    "/work/project/plugins/review/CLAUDE.md",
    AGENT_DEFINITION_FILE,
    "/work/project/commands/ship.MD",
    "/work/project/hooks/prompts/reminder.md",
    "/work/project/guides/independent-implementation/code-style/testing.md",
)
NON_INSTRUCTION_FILES = (
    SKILLS_INDEX_FILE, MARKDOWN_FILE, "/work/project/README.md", "/work/project/agents/sub/notes.md",
    "/work/project/Agents/reviewer.md", "/work/project/docs/claude.md", "/work/project/hooks/hooks.json",
    "/work/project/hooks/read_gate.py", "/work/project/MY_AGENTS.md", "/work/project/pre-hooks/x.md",
    "/work/project/my-agents/x.md", "/work/project/dpmedeiros-llm-harness/x.json",
)

SKILL_AUTHORING_GUIDE = "SKILL_AUTHORING.md"

EDIT_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")
class SkillAuthoringGateTest(support.GateTestCase):
    def test_given_an_edit_or_write_of_skill_md_when_authoring_guide_unread_then_it_is_denied_naming_the_guide(self):
        # Given each tool that can change a skill file
        for tool_name in ("Edit", "Write"):
            with self.subTest(tool_name=tool_name):
                event = support.pre_edit(SKILL_FILE, tool_name=tool_name)

                # When
                decision = self.decide_read(event)

                # Then
                self.assert_denied_naming(decision, self.docs_path("SKILL_AUTHORING.md"))

    def test_given_a_skill_md_outside_a_skills_directory_when_authoring_guide_unread_then_it_is_denied(self):
        # Given
        event = support.pre_edit(LOOSE_SKILL_FILE)

        # When
        decision = self.decide_read(event)

        # Then
        self.assert_denied_naming(decision, self.docs_path("SKILL_AUTHORING.md"))

    def test_given_a_file_under_a_skills_directory_when_authoring_guide_unread_then_it_is_denied(self):
        # Given
        event = support.pre_edit(SKILL_REFERENCE_FILE, tool_name="Write")

        # When
        decision = self.decide_read(event)

        # Then
        self.assert_denied_naming(decision, self.docs_path("SKILL_AUTHORING.md"))

    def test_given_a_subagent_skill_edit_when_authoring_guide_unread_then_it_is_denied(self):
        # Given
        event = support.pre_edit(SKILL_FILE, actor=support.SUBAGENT)

        # When
        decision = self.decide_read(event)

        # Then
        self.assert_denied_naming(decision, self.docs_path("SKILL_AUTHORING.md"))

    def test_given_the_authoring_guide_was_read_when_the_main_thread_edits_a_skill_doc_then_it_is_allowed(self):
        # Given
        reads = self.docs_reads(SKILL_AUTHORING_GUIDE)
        event = support.pre_edit(SKILL_FILE)

        # When
        decision = self.decide_read(event, after=reads)

        # Then
        self.assertIsNone(decision)

    def test_given_a_file_directly_under_skills_when_nothing_was_read_then_there_is_no_opinion(self):
        # Given
        event = support.pre_edit(SKILLS_INDEX_FILE)

        # When
        decision = self.decide_read(event)

        # Then
        self.assertIsNone(decision)

    def test_given_each_other_instruction_file_when_authoring_guide_unread_then_it_is_denied_naming_the_guide(self):
        for path in OTHER_INSTRUCTION_FILES:
            with self.subTest(path=path):
                # Given
                event = support.pre_edit(path)

                # When
                decision = self.decide_read(event)

                # Then
                self.assert_denied_naming(decision, self.docs_path("SKILL_AUTHORING.md"))
                self.assertNotIn("CODE_STYLE.md", decision.reason)

    def test_given_each_edit_tool_when_agents_md_is_edited_with_the_authoring_guide_unread_then_it_is_denied(self):
        for tool_name in EDIT_TOOLS:
            with self.subTest(tool_name=tool_name):
                # Given
                event = support.pre_edit(AGENTS_FILE, tool_name=tool_name)

                # When
                decision = self.decide_read(event)

                # Then
                self.assert_denied_naming(decision, self.docs_path("SKILL_AUTHORING.md"))

    def test_given_a_subagent_agent_definition_edit_when_authoring_guide_unread_then_it_is_denied(self):
        # Given
        event = support.pre_edit(AGENT_DEFINITION_FILE, actor=support.SUBAGENT)

        # When
        decision = self.decide_read(event)

        # Then
        self.assert_denied_naming(decision, self.docs_path("SKILL_AUTHORING.md"))

    def test_given_the_authoring_guide_was_read_when_the_main_thread_edits_each_instruction_file_then_it_is_allowed(self):
        for path in OTHER_INSTRUCTION_FILES:
            with self.subTest(path=path):
                # Given
                reads = self.docs_reads(SKILL_AUTHORING_GUIDE)
                event = support.pre_edit(path)

                # When
                decision = self.decide_read(event, after=reads)

                # Then
                self.assertIsNone(decision)


def defining_module(module, name):
    """The name of the module that defines the attribute, or None when the attribute is missing."""
    return getattr(getattr(module, name, None), "__module__", None)


class IsSkillFileTest(unittest.TestCase):
    def read_gate(self):
        return support.load_module("read_gate")

    def test_given_skill_md_or_a_file_under_a_skill_directory_when_checked_then_it_is_a_skill_file(self):
        for path in SKILL_FILES:
            with self.subTest(path=path):
                # Given the path

                # When
                result = self.read_gate().is_skill_file(path)

                # Then
                self.assertTrue(result)

    def test_given_other_files_including_one_directly_under_skills_when_checked_then_they_are_not_skill_files(self):
        for path in NON_SKILL_FILES:
            with self.subTest(path=path):
                # Given the path

                # When
                result = self.read_gate().is_skill_file(path)

                # Then
                self.assertFalse(result)


class IsInstructionFileTest(unittest.TestCase):
    def read_gate(self):
        return support.load_module("read_gate")

    def test_given_skill_files_and_other_agent_instruction_files_when_checked_then_they_are_instruction_files(self):
        for path in SKILL_FILES + OTHER_INSTRUCTION_FILES:
            with self.subTest(path=path):
                # When
                result = self.read_gate().is_instruction_file(path)

                # Then
                self.assertTrue(result)

    def test_given_other_markdown_and_non_markdown_files_when_checked_then_they_are_not_instruction_files(self):
        for path in NON_INSTRUCTION_FILES:
            with self.subTest(path=path):
                # When
                result = self.read_gate().is_instruction_file(path)

                # Then
                self.assertFalse(result)


if __name__ == "__main__":
    unittest.main()

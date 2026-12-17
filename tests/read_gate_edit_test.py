"""Tests for `read_gate` on file edits: the code guides, language guides, notebooks and skill files.

`decide_read_gate` pins the guide and language-guide lookups; `is_skill_file` is tested on its own below.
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
NOTEBOOK_PATH = "analysis.ipynb"

MOVED_HELPERS = ("is_skill_file", "guide_path", "language_guides")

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
    "/work/project/dpmedeiros-llm-harness/code-style/testing.md",
)
NON_INSTRUCTION_FILES = (
    SKILLS_INDEX_FILE, MARKDOWN_FILE, "/work/project/README.md", "/work/project/agents/sub/notes.md",
    "/work/project/Agents/reviewer.md", "/work/project/docs/claude.md", "/work/project/hooks/hooks.json",
    "/work/project/hooks/read_gate.py", "/work/project/MY_AGENTS.md", "/work/project/pre-hooks/x.md",
    "/work/project/my-agents/x.md", "/work/project/dpmedeiros-llm-harness/x.json",
)

CODE_GUIDES = ("CODE_STYLE.md",)
SKILL_AUTHORING_GUIDE = "SKILL_AUTHORING.md"

CODE_EXTENSIONS = (
    ".java", ".kt", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".py", ".sh", ".go",
    ".rs", ".rb", ".c", ".cc", ".cpp", ".h", ".hpp", ".cs", ".swift", ".scala", ".php",
)
UPPERCASE_CODE_FILES = ("Main.JAVA", "script.Py", "app.TS")
NON_CODE_EXTENSIONS = (".md", ".json", ".yml", ".toml", ".txt")
EDIT_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")
LANGUAGE_GUIDES = (
    (".js", "javascript"), (".jsx", "javascript"), (".mjs", "javascript"), (".cjs", "javascript"),
    (".ts", "javascript"), (".tsx", "javascript"), (".py", "python"), (".java", "java"), (".kt", "kotlin"),
    (".sh", "shell"), (".go", "go"), (".rs", "rust"),
)
LANGUAGE_GUIDE_STEMS = ("javascript", "python", "java", "kotlin", "shell", "go", "rust")
EXTENSIONS_WITHOUT_LANGUAGE_GUIDE = (".rb", ".c", ".cc", ".cpp", ".h", ".hpp", ".cs", ".swift", ".scala", ".php")

READ_PREFIXES = ("/home/user/.claude", "/home/user/.claude/plugins/cache/harness/1.0.0", "")


def reads_at(paths, actor=support.MAIN):
    return [support.post_read(path, actor) for path in paths]


class EditGateTest(support.GateTestCase):
    def add_language_guides(self):
        for _, stem in LANGUAGE_GUIDES:
            self.add_docs_file("code-style/" + stem + ".md")

    def test_given_a_main_thread_code_edit_when_no_guide_was_read_then_it_is_denied_not_asked(self):
        # Given
        event = support.pre_edit(JAVA_FILE)

        # When
        decision = self.decide_read(event)

        # Then
        self.assert_denied_naming(decision, *self.docs_paths(*CODE_GUIDES))
        self.assert_reason_omits(decision, self.docs_path("CLEAN_ARCHITECTURE.md"))

    def test_given_a_main_thread_code_edit_when_code_style_was_read_then_it_asks_to_delegate(self):
        # Given
        reads = self.docs_reads(*CODE_GUIDES)
        event = support.pre_edit(JAVA_FILE)

        # When
        decision = self.decide_read(event, after=reads)

        # Then
        self.assert_decision(decision, "ask")

    def test_given_an_empty_agent_id_when_code_style_was_read_then_the_edit_is_treated_as_main_thread(self):
        # Given
        reads = self.docs_reads(*CODE_GUIDES, actor=support.EMPTY_AGENT_ID)
        event = support.pre_edit(JAVA_FILE, actor=support.EMPTY_AGENT_ID)

        # When
        decision = self.decide_read(event, after=reads)

        # Then
        self.assert_decision(decision, "ask")

    def test_given_a_subagent_code_edit_when_no_guide_was_read_then_it_is_denied_naming_code_style(self):
        # Given
        event = support.pre_edit(JAVA_FILE, actor=support.SUBAGENT)

        # When
        decision = self.decide_read(event)

        # Then
        self.assert_denied_naming(decision, *self.docs_paths(*CODE_GUIDES))

    def test_given_a_subagent_code_edit_when_code_style_was_read_then_it_is_allowed(self):
        # Given
        reads = self.docs_reads(*CODE_GUIDES, actor=support.SUBAGENT)
        event = support.pre_edit(JAVA_FILE, actor=support.SUBAGENT)

        # When
        decision = self.decide_read(event, after=reads)

        # Then
        self.assertIsNone(decision)

    def test_given_a_forked_agent_code_edit_when_code_style_was_read_then_it_is_allowed_without_asking(self):
        # Given
        reads = self.docs_reads(*CODE_GUIDES, actor=support.FORK)
        event = support.pre_edit(JAVA_FILE, actor=support.FORK)

        # When
        decision = self.decide_read(event, after=reads)

        # Then
        self.assertIsNone(decision)

    def test_given_each_edit_tool_when_the_main_thread_edits_code_unread_then_each_is_denied(self):
        # Given each edit tool
        for tool_name in EDIT_TOOLS:
            with self.subTest(tool_name=tool_name):
                event = support.pre_edit(PYTHON_FILE, tool_name=tool_name)

                # When
                decision = self.decide_read(event)

                # Then
                self.assert_denied_naming(decision, *self.docs_paths(*CODE_GUIDES))

    def test_given_each_allowlisted_code_extension_when_a_subagent_edits_unread_then_it_is_denied(self):
        # Given each allowlisted extension
        for extension in CODE_EXTENSIONS:
            with self.subTest(extension=extension):
                event = support.pre_edit("/work/project/src/file" + extension, actor=support.SUBAGENT)

                # When
                decision = self.decide_read(event)

                # Then
                self.assert_denied_naming(decision, *self.docs_paths(*CODE_GUIDES))

    def test_given_uppercase_code_extensions_when_a_subagent_edits_unread_then_they_are_still_denied(self):
        # Given each uppercase or mixed-case file name
        for file_name in UPPERCASE_CODE_FILES:
            with self.subTest(file_name=file_name):
                event = support.pre_edit("/work/project/src/" + file_name, actor=support.SUBAGENT)

                # When
                decision = self.decide_read(event)

                # Then
                self.assert_denied_naming(decision, *self.docs_paths(*CODE_GUIDES))

    def test_given_docs_and_config_files_when_the_main_thread_edits_them_unread_then_there_is_no_opinion(self):
        # Given each non-code extension
        for extension in NON_CODE_EXTENSIONS:
            with self.subTest(extension=extension):
                event = support.pre_edit("/work/project/docs/notes" + extension)

                # When
                decision = self.decide_read(event)

                # Then
                self.assertIsNone(decision)

    def test_given_a_wrong_guide_was_read_when_a_subagent_edits_code_then_the_edit_guides_are_still_required(self):
        # Given
        reads = self.docs_reads("CLEAN_CODE.md", "README.md", actor=support.SUBAGENT)
        event = support.pre_edit(JAVA_FILE, actor=support.SUBAGENT)

        # When
        decision = self.decide_read(event, after=reads)

        # Then
        self.assert_denied_naming(decision, *self.docs_paths(*CODE_GUIDES))

    def test_given_guides_read_through_other_install_paths_when_a_subagent_edits_then_the_reads_count(self):
        # Given each place the guides can be read from
        for prefix in READ_PREFIXES:
            with self.subTest(prefix=prefix):
                guide_paths = [os.path.join(prefix, support.DOCS_DIR_NAME, name) for name in CODE_GUIDES]
                reads = reads_at(guide_paths, support.SUBAGENT)
                event = support.pre_edit(JAVA_FILE, actor=support.SUBAGENT)

                # When
                decision = self.decide_read(event, after=reads)

                # Then
                self.assertIsNone(decision)

    def test_given_guide_names_under_a_different_directory_when_a_subagent_edits_then_the_reads_do_not_count(self):
        # Given
        look_alike_paths = ["/home/user/not-" + support.DOCS_DIR_NAME + "/" + name for name in CODE_GUIDES]
        reads = reads_at(look_alike_paths, support.SUBAGENT)
        event = support.pre_edit(JAVA_FILE, actor=support.SUBAGENT)

        # When
        decision = self.decide_read(event, after=reads)

        # Then
        self.assert_denied_naming(decision, *self.docs_paths(*CODE_GUIDES))

    def test_given_a_python_guide_exists_when_a_subagent_edits_python_without_reading_it_then_deny_names_it(self):
        # Given
        self.add_docs_file("code-style/python.md")
        reads = self.docs_reads(*CODE_GUIDES, actor=support.SUBAGENT)
        event = support.pre_edit(PYTHON_FILE, actor=support.SUBAGENT)

        # When
        decision = self.decide_read(event, after=reads)

        # Then
        self.assert_denied_naming(decision, self.docs_path("code-style/python.md"))
        self.assert_reason_omits(decision, *self.docs_paths(*CODE_GUIDES))

    def test_given_a_python_guide_exists_when_a_subagent_reads_code_style_and_the_python_guide_then_the_python_edit_is_allowed(self):
        # Given
        self.add_docs_file("code-style/python.md")
        reads = self.docs_reads(*CODE_GUIDES, "code-style/python.md", actor=support.SUBAGENT)
        event = support.pre_edit(PYTHON_FILE, actor=support.SUBAGENT)

        # When
        decision = self.decide_read(event, after=reads)

        # Then
        self.assertIsNone(decision)

    def test_given_no_python_guide_exists_when_a_subagent_edits_python_unread_then_deny_omits_the_python_guide(self):
        # Given
        event = support.pre_edit(PYTHON_FILE, actor=support.SUBAGENT)

        # When
        decision = self.decide_read(event)

        # Then
        self.assert_denied_naming(decision, *self.docs_paths(*CODE_GUIDES))
        self.assert_reason_omits(decision, self.docs_path("code-style/python.md"))

    def test_given_no_python_guide_exists_when_a_subagent_reads_code_style_then_the_python_edit_is_allowed(self):
        # Given
        reads = self.docs_reads(*CODE_GUIDES, actor=support.SUBAGENT)
        event = support.pre_edit(PYTHON_FILE, actor=support.SUBAGENT)

        # When
        decision = self.decide_read(event, after=reads)

        # Then
        self.assertIsNone(decision)

    def test_given_every_language_guide_exists_when_a_subagent_edits_each_language_then_deny_names_its_guide(self):
        # Given every language guide on disk
        self.add_language_guides()
        for extension, stem in LANGUAGE_GUIDES:
            with self.subTest(extension=extension):
                event = support.pre_edit("/work/project/src/file" + extension, actor=support.SUBAGENT)

                # When
                decision = self.decide_read(event)

                # Then
                self.assert_denied_naming(decision, self.docs_path("code-style/" + stem + ".md"))

    def test_given_every_language_guide_exists_when_a_subagent_edits_an_unmapped_language_then_none_is_named(self):
        # Given every language guide on disk
        self.add_language_guides()
        for extension in EXTENSIONS_WITHOUT_LANGUAGE_GUIDE:
            with self.subTest(extension=extension):
                event = support.pre_edit("/work/project/src/file" + extension, actor=support.SUBAGENT)

                # When
                decision = self.decide_read(event)

                # Then
                self.assert_denied_naming(decision, *self.docs_paths(*CODE_GUIDES))
                self.assert_reason_omits(decision, self.docs_path("code-style"))

    def test_given_a_non_code_edit_by_the_main_thread_when_nothing_was_read_then_there_is_no_opinion(self):
        # Given
        event = support.pre_edit(MARKDOWN_FILE)

        # When
        decision = self.decide_read(event)

        # Then
        self.assertIsNone(decision)


class NotebookEditTest(support.GateTestCase):
    def language_guide_files(self):
        return ["code-style/" + stem + ".md" for stem in LANGUAGE_GUIDE_STEMS]

    def add_language_guides(self):
        for relative in self.language_guide_files():
            self.add_docs_file(relative)

    def test_given_a_notebook_edit_on_the_main_thread_when_code_style_was_read_then_it_asks_to_delegate(self):
        # Given every language guide exists but only the code style guide was read
        self.add_language_guides()
        reads = self.docs_reads(*CODE_GUIDES)
        event = support.pre_edit(NOTEBOOK_PATH, tool_name="NotebookEdit")

        # When
        decision = self.decide_read(event, after=reads)

        # Then
        self.assert_decision(decision, "ask")

    def test_given_a_notebook_edit_by_a_subagent_when_no_guide_was_read_then_it_is_denied_naming_code_style(self):
        # Given every language guide exists and none was read
        self.add_language_guides()
        event = support.pre_edit(NOTEBOOK_PATH, tool_name="NotebookEdit", actor=support.SUBAGENT)

        # When
        decision = self.decide_read(event)

        # Then
        self.assert_denied_naming(decision, *self.docs_paths(*CODE_GUIDES))
        self.assert_reason_omits(decision, *self.docs_paths(*self.language_guide_files()))

    def test_given_a_notebook_edit_by_a_subagent_when_code_style_was_read_then_it_is_allowed(self):
        # Given every language guide exists but only the code style guide was read
        self.add_language_guides()
        reads = self.docs_reads(*CODE_GUIDES, actor=support.SUBAGENT)
        event = support.pre_edit(NOTEBOOK_PATH, tool_name="NotebookEdit", actor=support.SUBAGENT)

        # When
        decision = self.decide_read(event, after=reads)

        # Then
        self.assertIsNone(decision)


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

    def test_given_a_skill_script_when_the_main_thread_edits_with_nothing_read_then_one_deny_names_every_guide(self):
        # Given
        event = support.pre_edit(SKILL_SCRIPT_FILE)

        # When
        decision = self.decide_read(event)

        # Then
        self.assert_denied_naming(decision, *self.docs_paths(*CODE_GUIDES, SKILL_AUTHORING_GUIDE))

    def test_given_a_skill_script_when_only_the_code_guides_were_read_then_deny_names_only_the_authoring_guide(self):
        # Given
        reads = self.docs_reads(*CODE_GUIDES)
        event = support.pre_edit(SKILL_SCRIPT_FILE)

        # When
        decision = self.decide_read(event, after=reads)

        # Then
        self.assert_denied_naming(decision, self.docs_path("SKILL_AUTHORING.md"))
        self.assert_reason_omits(decision, *self.docs_paths(*CODE_GUIDES))

    def test_given_a_skill_script_when_only_the_authoring_guide_was_read_then_deny_names_only_the_code_guides(self):
        # Given
        reads = self.docs_reads(SKILL_AUTHORING_GUIDE, actor=support.SUBAGENT)
        event = support.pre_edit(SKILL_SCRIPT_FILE, actor=support.SUBAGENT)

        # When
        decision = self.decide_read(event, after=reads)

        # Then
        self.assert_denied_naming(decision, *self.docs_paths(*CODE_GUIDES))
        self.assert_reason_omits(decision, self.docs_path("SKILL_AUTHORING.md"))

    def test_given_a_skill_script_when_both_guide_sets_were_read_then_the_main_thread_asks(self):
        # Given
        reads = self.docs_reads(*CODE_GUIDES, SKILL_AUTHORING_GUIDE)
        event = support.pre_edit(SKILL_SCRIPT_FILE)

        # When
        decision = self.decide_read(event, after=reads)

        # Then
        self.assert_decision(decision, "ask")

    def test_given_a_skill_script_when_both_guide_sets_were_read_then_a_subagent_is_allowed(self):
        # Given
        reads = self.docs_reads(*CODE_GUIDES, SKILL_AUTHORING_GUIDE, actor=support.SUBAGENT)
        event = support.pre_edit(SKILL_SCRIPT_FILE, actor=support.SUBAGENT)

        # When
        decision = self.decide_read(event, after=reads)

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
                self.assert_reason_omits(decision, *self.docs_paths(*CODE_GUIDES))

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


class MovedHelpersTest(unittest.TestCase):
    def test_given_the_helpers_that_moved_from_gate_rules_when_read_gate_is_imported_then_it_defines_each_itself(self):
        # Given
        read_gate = support.load_module("read_gate")

        # When
        defined_in = {name: defining_module(read_gate, name) for name in MOVED_HELPERS}

        # Then
        self.assertEqual({name: "read_gate" for name in MOVED_HELPERS}, defined_in)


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

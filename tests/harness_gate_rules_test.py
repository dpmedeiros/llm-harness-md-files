"""Tests for the harness gate rule table: edit, agent dispatch, review skill, plan exit and stop rules."""
import os
import sys
import unittest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
if TESTS_DIR not in sys.path:
    sys.path.insert(0, TESTS_DIR)

import harness_gate_support as support  # noqa: E402

JAVA_FILE = "/work/project/src/Service.java"
PYTHON_FILE = "/work/project/tools/build.py"
MARKDOWN_FILE = "/work/project/docs/notes.md"
SKILL_FILE = "/work/project/skills/review/SKILL.md"
LOOSE_SKILL_FILE = "/work/project/plugins/review/SKILL.md"
SKILL_REFERENCE_FILE = "/work/project/skills/review/references/checklist.md"
SKILL_SCRIPT_FILE = "/work/project/skills/review/scripts/check.py"
SKILLS_INDEX_FILE = "/work/project/skills/README.md"

CODE_GUIDES = ("CODE_STYLE.md", "CLEAN_ARCHITECTURE.md")
REVIEW_GUIDES = ("CLEAN_CODE.md", "CLEAN_ARCHITECTURE.md")
SKILL_AUTHORING_GUIDE = "SKILL_AUTHORING.md"
IMPLEMENTATION_PROCEDURE = "references/implementation.md"
HEADING = "## Clean code and architecture"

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
EXTENSIONS_WITHOUT_LANGUAGE_GUIDE = (".rb", ".c", ".cc", ".cpp", ".h", ".hpp", ".cs", ".swift", ".scala", ".php")

READ_PREFIXES = ("/home/user/.claude", "/home/user/.claude/plugins/cache/harness/1.0.0", "")

CODING_CAPABLE_TYPES = (None, "general-purpose", "claude", "fork", "custom-implementer")
READ_ONLY_TYPES = ("Explore", "Plan", "claude-code-guide", "statusline-setup", "web-fetch")

REVIEW_SKILLS = (
    "code-review",
    "security-review",
    "engineering:code-review",
    "off-platform-core:code-review",
    "mattpocock-skills:code-review",
    "plugin:security-review",
)
NON_REVIEW_SKILLS = (
    "engineering:architecture",
    "tdd",
    "mattpocock-skills:tdd",
    "code-review-helper",
    "engineering:code-reviewer",
    "review",
    "team:code-review:extra",
)
BLOCKING_REVIEW_SKILLS = ("code-review", "security-review", "engineering:code-review", "off-platform-core:code-review")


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
        decision = self.decide_pre(event)

        # Then
        self.assert_denied_naming(decision, *self.docs_paths(*CODE_GUIDES))

    def test_given_a_main_thread_code_edit_when_only_code_style_was_read_then_deny_names_only_the_missing_guide(self):
        # Given
        reads = self.docs_reads("CODE_STYLE.md")
        event = support.pre_edit(JAVA_FILE)

        # When
        decision = self.decide_pre(event, after=reads)

        # Then
        self.assert_denied_naming(decision, self.docs_path("CLEAN_ARCHITECTURE.md"))
        self.assert_reason_omits(decision, self.docs_path("CODE_STYLE.md"))

    def test_given_a_main_thread_code_edit_when_both_guides_were_read_then_it_asks_to_delegate(self):
        # Given
        reads = self.docs_reads(*CODE_GUIDES)
        event = support.pre_edit(JAVA_FILE)

        # When
        decision = self.decide_pre(event, after=reads)

        # Then
        self.assert_decision(decision, "ask")

    def test_given_an_empty_agent_id_when_both_guides_were_read_then_the_edit_is_treated_as_main_thread(self):
        # Given
        reads = self.docs_reads(*CODE_GUIDES, actor=support.EMPTY_AGENT_ID)
        event = support.pre_edit(JAVA_FILE, actor=support.EMPTY_AGENT_ID)

        # When
        decision = self.decide_pre(event, after=reads)

        # Then
        self.assert_decision(decision, "ask")

    def test_given_a_subagent_code_edit_when_no_guide_was_read_then_it_is_denied_naming_both_guides(self):
        # Given
        event = support.pre_edit(JAVA_FILE, actor=support.SUBAGENT)

        # When
        decision = self.decide_pre(event)

        # Then
        self.assert_denied_naming(decision, *self.docs_paths(*CODE_GUIDES))

    def test_given_a_subagent_code_edit_when_both_guides_were_read_then_it_is_allowed(self):
        # Given
        reads = self.docs_reads(*CODE_GUIDES, actor=support.SUBAGENT)
        event = support.pre_edit(JAVA_FILE, actor=support.SUBAGENT)

        # When
        decision = self.decide_pre(event, after=reads)

        # Then
        self.assertIsNone(decision)

    def test_given_a_forked_agent_code_edit_when_both_guides_were_read_then_it_is_allowed_without_asking(self):
        # Given
        reads = self.docs_reads(*CODE_GUIDES, actor=support.FORK)
        event = support.pre_edit(JAVA_FILE, actor=support.FORK)

        # When
        decision = self.decide_pre(event, after=reads)

        # Then
        self.assertIsNone(decision)

    def test_given_each_edit_tool_when_the_main_thread_edits_code_unread_then_each_is_denied(self):
        # Given each edit tool
        for tool_name in EDIT_TOOLS:
            with self.subTest(tool_name=tool_name):
                event = support.pre_edit(PYTHON_FILE, tool_name=tool_name)

                # When
                decision = self.decide_pre(event)

                # Then
                self.assert_denied_naming(decision, *self.docs_paths(*CODE_GUIDES))

    def test_given_each_allowlisted_code_extension_when_a_subagent_edits_unread_then_it_is_denied(self):
        # Given each allowlisted extension
        for extension in CODE_EXTENSIONS:
            with self.subTest(extension=extension):
                event = support.pre_edit("/work/project/src/file" + extension, actor=support.SUBAGENT)

                # When
                decision = self.decide_pre(event)

                # Then
                self.assert_denied_naming(decision, *self.docs_paths(*CODE_GUIDES))

    def test_given_uppercase_code_extensions_when_a_subagent_edits_unread_then_they_are_still_denied(self):
        # Given each uppercase or mixed-case file name
        for file_name in UPPERCASE_CODE_FILES:
            with self.subTest(file_name=file_name):
                event = support.pre_edit("/work/project/src/" + file_name, actor=support.SUBAGENT)

                # When
                decision = self.decide_pre(event)

                # Then
                self.assert_denied_naming(decision, *self.docs_paths(*CODE_GUIDES))

    def test_given_docs_and_config_files_when_the_main_thread_edits_them_unread_then_there_is_no_opinion(self):
        # Given each non-code extension
        for extension in NON_CODE_EXTENSIONS:
            with self.subTest(extension=extension):
                event = support.pre_edit("/work/project/docs/notes" + extension)

                # When
                decision = self.decide_pre(event)

                # Then
                self.assertIsNone(decision)

    def test_given_a_wrong_guide_was_read_when_a_subagent_edits_code_then_the_edit_guides_are_still_required(self):
        # Given
        reads = self.docs_reads("CLEAN_CODE.md", "README.md", actor=support.SUBAGENT)
        event = support.pre_edit(JAVA_FILE, actor=support.SUBAGENT)

        # When
        decision = self.decide_pre(event, after=reads)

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
                decision = self.decide_pre(event, after=reads)

                # Then
                self.assertIsNone(decision)

    def test_given_guide_names_under_a_different_directory_when_a_subagent_edits_then_the_reads_do_not_count(self):
        # Given
        look_alike_paths = ["/home/user/not-" + support.DOCS_DIR_NAME + "/" + name for name in CODE_GUIDES]
        reads = reads_at(look_alike_paths, support.SUBAGENT)
        event = support.pre_edit(JAVA_FILE, actor=support.SUBAGENT)

        # When
        decision = self.decide_pre(event, after=reads)

        # Then
        self.assert_denied_naming(decision, *self.docs_paths(*CODE_GUIDES))

    def test_given_a_python_guide_exists_when_a_subagent_edits_python_without_reading_it_then_deny_names_it(self):
        # Given
        self.add_docs_file("code-style/python.md")
        reads = self.docs_reads(*CODE_GUIDES, actor=support.SUBAGENT)
        event = support.pre_edit(PYTHON_FILE, actor=support.SUBAGENT)

        # When
        decision = self.decide_pre(event, after=reads)

        # Then
        self.assert_denied_naming(decision, self.docs_path("code-style/python.md"))
        self.assert_reason_omits(decision, *self.docs_paths(*CODE_GUIDES))

    def test_given_a_python_guide_exists_when_a_subagent_reads_all_three_then_the_python_edit_is_allowed(self):
        # Given
        self.add_docs_file("code-style/python.md")
        reads = self.docs_reads(*CODE_GUIDES, "code-style/python.md", actor=support.SUBAGENT)
        event = support.pre_edit(PYTHON_FILE, actor=support.SUBAGENT)

        # When
        decision = self.decide_pre(event, after=reads)

        # Then
        self.assertIsNone(decision)

    def test_given_no_python_guide_exists_when_a_subagent_edits_python_unread_then_deny_omits_the_python_guide(self):
        # Given
        event = support.pre_edit(PYTHON_FILE, actor=support.SUBAGENT)

        # When
        decision = self.decide_pre(event)

        # Then
        self.assert_denied_naming(decision, *self.docs_paths(*CODE_GUIDES))
        self.assert_reason_omits(decision, self.docs_path("code-style/python.md"))

    def test_given_no_python_guide_exists_when_a_subagent_reads_the_two_guides_then_the_python_edit_is_allowed(self):
        # Given
        reads = self.docs_reads(*CODE_GUIDES, actor=support.SUBAGENT)
        event = support.pre_edit(PYTHON_FILE, actor=support.SUBAGENT)

        # When
        decision = self.decide_pre(event, after=reads)

        # Then
        self.assertIsNone(decision)

    def test_given_every_language_guide_exists_when_a_subagent_edits_each_language_then_deny_names_its_guide(self):
        # Given every language guide on disk
        self.add_language_guides()
        for extension, stem in LANGUAGE_GUIDES:
            with self.subTest(extension=extension):
                event = support.pre_edit("/work/project/src/file" + extension, actor=support.SUBAGENT)

                # When
                decision = self.decide_pre(event)

                # Then
                self.assert_denied_naming(decision, self.docs_path("code-style/" + stem + ".md"))

    def test_given_every_language_guide_exists_when_a_subagent_edits_an_unmapped_language_then_none_is_named(self):
        # Given every language guide on disk
        self.add_language_guides()
        for extension in EXTENSIONS_WITHOUT_LANGUAGE_GUIDE:
            with self.subTest(extension=extension):
                event = support.pre_edit("/work/project/src/file" + extension, actor=support.SUBAGENT)

                # When
                decision = self.decide_pre(event)

                # Then
                self.assert_denied_naming(decision, *self.docs_paths(*CODE_GUIDES))
                self.assert_reason_omits(decision, self.docs_path("code-style"))

    def test_given_a_non_code_edit_by_the_main_thread_when_nothing_was_read_then_there_is_no_opinion(self):
        # Given
        event = support.pre_edit(MARKDOWN_FILE)

        # When
        decision = self.decide_pre(event)

        # Then
        self.assertIsNone(decision)

    def test_given_an_unrelated_tool_when_nothing_was_read_then_there_is_no_opinion(self):
        # Given
        event = support.pre_other_tool("Grep")

        # When
        decision = self.decide_pre(event)

        # Then
        self.assertIsNone(decision)


class SkillAuthoringGateTest(support.GateTestCase):
    def test_given_an_edit_or_write_of_skill_md_when_authoring_guide_unread_then_it_is_denied_naming_the_guide(self):
        # Given each tool that can change a skill file
        for tool_name in ("Edit", "Write"):
            with self.subTest(tool_name=tool_name):
                event = support.pre_edit(SKILL_FILE, tool_name=tool_name)

                # When
                decision = self.decide_pre(event)

                # Then
                self.assert_denied_naming(decision, self.docs_path("SKILL_AUTHORING.md"))

    def test_given_a_skill_md_outside_a_skills_directory_when_authoring_guide_unread_then_it_is_denied(self):
        # Given
        event = support.pre_edit(LOOSE_SKILL_FILE)

        # When
        decision = self.decide_pre(event)

        # Then
        self.assert_denied_naming(decision, self.docs_path("SKILL_AUTHORING.md"))

    def test_given_a_file_under_a_skills_directory_when_authoring_guide_unread_then_it_is_denied(self):
        # Given
        event = support.pre_edit(SKILL_REFERENCE_FILE, tool_name="Write")

        # When
        decision = self.decide_pre(event)

        # Then
        self.assert_denied_naming(decision, self.docs_path("SKILL_AUTHORING.md"))

    def test_given_a_subagent_skill_edit_when_authoring_guide_unread_then_it_is_denied(self):
        # Given
        event = support.pre_edit(SKILL_FILE, actor=support.SUBAGENT)

        # When
        decision = self.decide_pre(event)

        # Then
        self.assert_denied_naming(decision, self.docs_path("SKILL_AUTHORING.md"))

    def test_given_the_authoring_guide_was_read_when_the_main_thread_edits_a_skill_doc_then_it_is_allowed(self):
        # Given
        reads = self.docs_reads(SKILL_AUTHORING_GUIDE)
        event = support.pre_edit(SKILL_FILE)

        # When
        decision = self.decide_pre(event, after=reads)

        # Then
        self.assertIsNone(decision)

    def test_given_a_file_directly_under_skills_when_nothing_was_read_then_there_is_no_opinion(self):
        # Given
        event = support.pre_edit(SKILLS_INDEX_FILE)

        # When
        decision = self.decide_pre(event)

        # Then
        self.assertIsNone(decision)

    def test_given_a_skill_script_when_the_main_thread_edits_with_nothing_read_then_one_deny_names_every_guide(self):
        # Given
        event = support.pre_edit(SKILL_SCRIPT_FILE)

        # When
        decision = self.decide_pre(event)

        # Then
        self.assert_denied_naming(decision, *self.docs_paths(*CODE_GUIDES, SKILL_AUTHORING_GUIDE))

    def test_given_a_skill_script_when_only_the_code_guides_were_read_then_deny_names_only_the_authoring_guide(self):
        # Given
        reads = self.docs_reads(*CODE_GUIDES)
        event = support.pre_edit(SKILL_SCRIPT_FILE)

        # When
        decision = self.decide_pre(event, after=reads)

        # Then
        self.assert_denied_naming(decision, self.docs_path("SKILL_AUTHORING.md"))
        self.assert_reason_omits(decision, *self.docs_paths(*CODE_GUIDES))

    def test_given_a_skill_script_when_only_the_authoring_guide_was_read_then_deny_names_only_the_code_guides(self):
        # Given
        reads = self.docs_reads(SKILL_AUTHORING_GUIDE, actor=support.SUBAGENT)
        event = support.pre_edit(SKILL_SCRIPT_FILE, actor=support.SUBAGENT)

        # When
        decision = self.decide_pre(event, after=reads)

        # Then
        self.assert_denied_naming(decision, *self.docs_paths(*CODE_GUIDES))
        self.assert_reason_omits(decision, self.docs_path("SKILL_AUTHORING.md"))

    def test_given_a_skill_script_when_both_guide_sets_were_read_then_the_main_thread_asks(self):
        # Given
        reads = self.docs_reads(*CODE_GUIDES, SKILL_AUTHORING_GUIDE)
        event = support.pre_edit(SKILL_SCRIPT_FILE)

        # When
        decision = self.decide_pre(event, after=reads)

        # Then
        self.assert_decision(decision, "ask")

    def test_given_a_skill_script_when_both_guide_sets_were_read_then_a_subagent_is_allowed(self):
        # Given
        reads = self.docs_reads(*CODE_GUIDES, SKILL_AUTHORING_GUIDE, actor=support.SUBAGENT)
        event = support.pre_edit(SKILL_SCRIPT_FILE, actor=support.SUBAGENT)

        # When
        decision = self.decide_pre(event, after=reads)

        # Then
        self.assertIsNone(decision)


class AgentDispatchGateTest(support.GateTestCase):
    def test_given_coding_capable_agent_types_when_dispatched_unread_then_deny_names_the_procedure(self):
        # Given each coding-capable type, including a missing one
        for subagent_type in CODING_CAPABLE_TYPES:
            with self.subTest(subagent_type=subagent_type):
                event = support.pre_agent(subagent_type)

                # When
                decision = self.decide_pre(event)

                # Then
                self.assert_denied_naming(decision, self.docs_path(IMPLEMENTATION_PROCEDURE))

    def test_given_read_only_agent_types_when_dispatched_unread_then_there_is_no_opinion(self):
        # Given each read-only type
        for subagent_type in READ_ONLY_TYPES:
            with self.subTest(subagent_type=subagent_type):
                event = support.pre_agent(subagent_type)

                # When
                decision = self.decide_pre(event)

                # Then
                self.assertIsNone(decision)

    def test_given_the_procedure_was_read_when_a_coding_agent_is_dispatched_then_it_is_allowed(self):
        # Given
        reads = self.docs_reads(IMPLEMENTATION_PROCEDURE)
        event = support.pre_agent("general-purpose")

        # When
        decision = self.decide_pre(event, after=reads)

        # Then
        self.assertIsNone(decision)

    def test_given_a_different_guide_was_read_when_a_coding_agent_is_dispatched_then_it_is_denied(self):
        # Given
        reads = self.docs_reads(*CODE_GUIDES)
        event = support.pre_agent("general-purpose")

        # When
        decision = self.decide_pre(event, after=reads)

        # Then
        self.assert_denied_naming(decision, self.docs_path(IMPLEMENTATION_PROCEDURE))

    def test_given_a_subagent_when_it_dispatches_a_coding_agent_unread_then_it_is_denied(self):
        # Given
        event = support.pre_agent("general-purpose", actor=support.SUBAGENT)

        # When
        decision = self.decide_pre(event)

        # Then
        self.assert_denied_naming(decision, self.docs_path(IMPLEMENTATION_PROCEDURE))


class ReviewSkillGateTest(support.GateTestCase):
    def test_given_review_skills_when_called_with_no_guide_read_then_deny_names_both_review_guides(self):
        # Given each review skill name
        for skill in REVIEW_SKILLS:
            with self.subTest(skill=skill):
                event = support.pre_skill(skill)

                # When
                decision = self.decide_pre(event)

                # Then
                self.assert_denied_naming(decision, *self.docs_paths(*REVIEW_GUIDES))

    def test_given_review_skills_when_both_review_guides_were_read_then_they_are_allowed(self):
        # Given
        reads = self.docs_reads(*REVIEW_GUIDES)

        for skill in REVIEW_SKILLS:
            with self.subTest(skill=skill):
                event = support.pre_skill(skill)

                # When
                decision = self.decide_pre(event, after=reads)

                # Then
                self.assertIsNone(decision)

    def test_given_only_clean_architecture_was_read_when_a_review_skill_is_called_then_deny_names_clean_code(self):
        # Given
        reads = self.docs_reads("CLEAN_ARCHITECTURE.md")
        event = support.pre_skill("engineering:code-review")

        # When
        decision = self.decide_pre(event, after=reads)

        # Then
        self.assert_denied_naming(decision, self.docs_path("CLEAN_CODE.md"))
        self.assert_reason_omits(decision, self.docs_path("CLEAN_ARCHITECTURE.md"))

    def test_given_skills_whose_last_segment_is_not_a_review_name_when_called_unread_then_no_opinion(self):
        # Given each non-review skill name
        for skill in NON_REVIEW_SKILLS:
            with self.subTest(skill=skill):
                event = support.pre_skill(skill)

                # When
                decision = self.decide_pre(event)

                # Then
                self.assertIsNone(decision)

    def test_given_the_exempt_review_skill_when_called_unread_then_it_is_still_denied_before_the_stop_rule(self):
        # Given: the mattpocock-skills exemption applies to the stop rule only
        event = support.pre_skill("mattpocock-skills:code-review")

        # When
        decision = self.decide_pre(event)

        # Then
        self.assert_denied_naming(decision, *self.docs_paths(*REVIEW_GUIDES))


class ExitPlanModeGateTest(support.GateTestCase):
    def test_given_no_reduction_review_when_exiting_plan_mode_then_it_is_denied(self):
        # Given
        event = support.pre_exit_plan_mode()

        # When
        decision = self.decide_pre(event)

        # Then
        self.assert_decision(decision, "deny")

    def test_given_the_reduction_skill_was_called_when_exiting_plan_mode_then_it_is_allowed(self):
        # Given each way the skill name can appear
        for skill in ("architectural-reduction-review", "engineering-writing:architectural-reduction-review"):
            with self.subTest(skill=skill):
                skill_call = support.post_skill(skill)
                event = support.pre_exit_plan_mode()

                # When
                decision = self.decide_pre(event, after=[skill_call])

                # Then
                self.assertIsNone(decision)

    def test_given_the_reduction_skill_was_typed_as_a_slash_command_when_exiting_plan_mode_then_it_is_allowed(self):
        # Given
        typed_command = support.slash_command("engineering-writing:architectural-reduction-review")
        event = support.pre_exit_plan_mode()

        # When
        decision = self.decide_pre(event, after=[typed_command])

        # Then
        self.assertIsNone(decision)

    def test_given_the_reduction_skill_file_was_read_when_exiting_plan_mode_then_it_is_allowed(self):
        # Given
        read = support.post_read("/home/user/.claude/skills/architectural-reduction-review/SKILL.md")
        event = support.pre_exit_plan_mode()

        # When
        decision = self.decide_pre(event, after=[read])

        # Then
        self.assertIsNone(decision)

    def test_given_other_skills_and_files_were_used_when_exiting_plan_mode_then_it_is_denied(self):
        # Given
        usage = [
            support.post_skill("engineering:architecture"),
            support.post_read("/home/user/.claude/skills/architectural-reduction-review/README.md"),
            support.post_read("/home/user/.claude/skills/other-review/SKILL.md"),
        ]
        event = support.pre_exit_plan_mode()

        # When
        decision = self.decide_pre(event, after=usage)

        # Then
        self.assert_decision(decision, "deny")


class StopGateTest(support.GateTestCase):
    def test_given_a_review_in_the_turn_when_the_reply_lacks_the_heading_then_it_is_blocked_naming_the_section(self):
        # Given
        review = support.post_skill("engineering:code-review")
        event = support.stop_event("Findings: none.")

        # When
        decision = self.decide_stop(event, after=[review])

        # Then
        self.assert_decision(decision, "block")
        self.assertIn(HEADING, decision.reason)

    def test_given_each_review_skill_when_the_reply_lacks_the_heading_then_the_stop_is_blocked(self):
        # Given each non-exempt review skill name
        for skill in BLOCKING_REVIEW_SKILLS:
            with self.subTest(skill=skill):
                review = support.post_skill(skill)
                event = support.stop_event("Findings: none.")

                # When
                decision = self.decide_stop(event, after=[review])

                # Then
                self.assert_decision(decision, "block")

    def test_given_a_review_in_the_turn_when_the_reply_has_the_heading_then_it_is_not_blocked(self):
        # Given
        review = support.post_skill("engineering:code-review")
        event = support.stop_event("Findings: none.\n\n" + HEADING + "\n- Nothing to flag.\n")

        # When
        decision = self.decide_stop(event, after=[review])

        # Then
        self.assertIsNone(decision)

    def test_given_a_reply_with_only_part_of_the_heading_when_a_review_ran_then_it_is_blocked(self):
        # Given
        review = support.post_skill("code-review")
        event = support.stop_event("## Clean code\n- Nothing to flag.")

        # When
        decision = self.decide_stop(event, after=[review])

        # Then
        self.assert_decision(decision, "block")

    def test_given_the_stop_hook_is_already_active_when_a_review_reply_lacks_the_heading_then_it_is_not_blocked(self):
        # Given
        review = support.post_skill("code-review")
        event = support.stop_event("Findings: none.", stop_hook_active=True)

        # When
        decision = self.decide_stop(event, after=[review])

        # Then
        self.assertIsNone(decision)

    def test_given_a_review_in_an_earlier_turn_when_a_later_turn_stops_then_it_is_not_blocked(self):
        # Given
        review = support.post_skill("code-review", prompt_id=support.PROMPT_ID)
        event = support.stop_event("Done.", prompt_id=support.OTHER_PROMPT_ID)

        # When
        decision = self.decide_stop(event, after=[review])

        # Then
        self.assertIsNone(decision)

    def test_given_findings_were_reported_through_the_tool_after_the_review_when_stopping_then_it_is_not_blocked(self):
        # Given
        usage = [support.post_skill("code-review"), support.post_report_findings()]
        event = support.stop_event("Reported through the findings tool.")

        # When
        decision = self.decide_stop(event, after=usage)

        # Then
        self.assertIsNone(decision)

    def test_given_findings_were_reported_before_the_review_when_stopping_then_it_is_blocked(self):
        # Given
        usage = [support.post_report_findings(), support.post_skill("code-review")]
        event = support.stop_event("Done.")

        # When
        decision = self.decide_stop(event, after=usage)

        # Then
        self.assert_decision(decision, "block")

    def test_given_findings_were_reported_in_another_turn_when_the_review_turn_stops_then_it_is_blocked(self):
        # Given
        usage = [
            support.post_skill("code-review", prompt_id=support.PROMPT_ID),
            support.post_report_findings(prompt_id=support.OTHER_PROMPT_ID),
        ]
        event = support.stop_event("Done.", prompt_id=support.PROMPT_ID)

        # When
        decision = self.decide_stop(event, after=usage)

        # Then
        self.assert_decision(decision, "block")

    def test_given_the_exempt_standards_review_when_the_reply_lacks_the_heading_then_it_is_not_blocked(self):
        # Given
        review = support.post_skill("mattpocock-skills:code-review")
        event = support.stop_event("Standards and spec findings.")

        # When
        decision = self.decide_stop(event, after=[review])

        # Then
        self.assertIsNone(decision)

    def test_given_a_typed_review_command_when_the_reply_lacks_the_heading_then_it_is_blocked(self):
        # Given
        typed_command = support.slash_command("code-review")
        event = support.stop_event("Findings: none.")

        # When
        decision = self.decide_stop(event, after=[typed_command])

        # Then
        self.assert_decision(decision, "block")

    def test_given_the_typed_exempt_review_command_when_the_reply_lacks_the_heading_then_it_is_not_blocked(self):
        # Given
        typed_command = support.slash_command("mattpocock-skills:code-review")
        event = support.stop_event("Standards and spec findings.")

        # When
        decision = self.decide_stop(event, after=[typed_command])

        # Then
        self.assertIsNone(decision)

    def test_given_a_non_review_skill_when_stopping_without_the_heading_then_it_is_not_blocked(self):
        # Given
        usage = [support.post_skill("mattpocock-skills:tdd"), support.post_skill("engineering:architecture")]
        event = support.stop_event("Done.")

        # When
        decision = self.decide_stop(event, after=usage)

        # Then
        self.assertIsNone(decision)

    def test_given_no_skill_was_used_when_stopping_without_the_heading_then_it_is_not_blocked(self):
        # Given
        event = support.stop_event("Done.")

        # When
        decision = self.decide_stop(event)

        # Then
        self.assertIsNone(decision)


if __name__ == "__main__":
    unittest.main()

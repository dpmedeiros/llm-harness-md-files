"""Tests for `read_gate.handle_read_gate`: loading the ledger, deciding and formatting the PreToolUse output.

Which entries an agent sees (isolation, fork inheritance) is pinned in `ledger_store_test.py`.
"""
import json
import os
from pathlib import Path
import re
import sys
import unittest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
if TESTS_DIR not in sys.path:
    sys.path.insert(0, TESTS_DIR)

import gate_test_support as support  # noqa: E402

JAVA_FILE = "/work/project/src/Service.java"
CODE_GUIDES = ("CODE_STYLE.md",)
BASH_COMMANDS_ABOUT_CODE = ("javap -c Foo", 'git commit -m "msg"')
SKILL_ID = re.compile(r"\b(?:[\w-]+(?::[\w-]+)+|independent-implementation)\b")


class HandleReadGateTest(support.GateTestCase):
    def bundled_skill_id(self, name):
        root = Path(support.REPO_ROOT)
        manifest = json.loads((root / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
        skill = (root / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn(f"name: {name}", skill.split("---", 2)[1].splitlines())
        return f"{manifest['name']}:{name}"

    def test_given_unread_guides_when_a_call_is_denied_then_the_reason_names_the_paths_and_matching_skills(self):
        self.add_docs_file("code-style/javascript.md")
        authoring = self.bundled_skill_id("check-instruction-and-plugin-changes")
        review = self.bundled_skill_id("code-review")
        cases = (
            (support.pre_edit(JAVA_FILE), CODE_GUIDES, {"independent-implementation"}),
            (support.pre_edit("AGENTS.md"), ("SKILL_AUTHORING.md",), {authoring}),
            (
                support.pre_edit("skills/example/scripts/build.js"),
                ("CODE_STYLE.md", "code-style/javascript.md", "SKILL_AUTHORING.md"),
                {"independent-implementation", authoring},
            ),
            (support.pre_agent("general-purpose"), ("references/implementation.md",), {"independent-implementation"}),
            (support.pre_skill("security-review"), ("CLEAN_CODE.md", "CLEAN_ARCHITECTURE.md"), {review}),
        )
        guide_pattern = re.escape(self.docs_root) + r"/[\w./-]+\.md\b"
        required_guide = re.compile(r"^- (" + guide_pattern + r")$", re.MULTILINE)
        fallback = self.docs_path("references/implementation.md")

        for event, guides, skills in cases:
            with self.subTest(call=event["tool_input"]):
                output = self.handle_read(event)

                self.assert_pre_tool_use_output(output, "deny")
                reason = output["hookSpecificOutput"]["permissionDecisionReason"]
                required = set(required_guide.findall(reason))
                self.assertEqual(set(self.docs_paths(*guides)), required)
                optional = set(re.findall(guide_pattern, reason)) - required
                self.assertEqual({fallback} if "CODE_STYLE.md" in guides else set(), optional)
                self.assertEqual(skills, set(SKILL_ID.findall(reason)))

    def test_given_no_ledger_yet_when_a_main_thread_edits_code_then_the_edit_is_denied_with_the_hook_output(self):
        # Given
        event = support.pre_edit(JAVA_FILE)

        # When
        output = self.handle_read(event)

        # Then
        self.assert_pre_tool_use_output(output, "deny")
        reason = output["hookSpecificOutput"]["permissionDecisionReason"]
        for path in self.docs_paths(*CODE_GUIDES):
            self.assertIn(path, reason)

    def test_given_code_style_was_read_when_a_main_thread_edits_code_then_the_edit_asks(self):
        # Given
        self.record(*self.docs_reads(*CODE_GUIDES))
        event = support.pre_edit(JAVA_FILE)

        # When
        output = self.handle_read(event)

        # Then
        self.assert_pre_tool_use_output(output, "ask")

    def test_given_no_design_review_when_the_main_thread_exits_plan_mode_then_the_hook_stays_silent(self):
        # Given
        event = support.pre_exit_plan_mode()

        # When
        output = self.handle_read(event)

        # Then
        self.assertIsNone(output)

    def test_given_the_implementation_procedure_was_read_when_a_coding_agent_is_dispatched_then_it_is_allowed(self):
        # Given
        self.record(*self.docs_reads("references/implementation.md"))
        event = support.pre_agent("general-purpose")

        # When
        output = self.handle_read(event)

        # Then
        self.assertIsNone(output)

    def test_given_no_review_guides_read_when_a_review_skill_is_called_then_it_is_denied(self):
        # Given
        event = support.pre_skill("engineering:code-review")

        # When
        output = self.handle_read(event)

        # Then
        self.assert_pre_tool_use_output(output, "deny")

    def test_given_bash_commands_when_handled_then_they_are_ignored(self):
        # Given commands that the shell guard decides on, with nothing read
        for command in BASH_COMMANDS_ABOUT_CODE:
            with self.subTest(command=command):
                event = support.pre_bash(command)

                # When
                output = self.handle_read(event)

                # Then
                self.assertIsNone(output)


class DefaultDocsRootTest(unittest.TestCase):
    def test_given_the_installed_plugin_when_the_default_docs_root_is_resolved_then_it_is_the_guides_directory(self):
        # Given
        expected = os.path.realpath(os.path.join(support.REPO_ROOT, support.DOCS_DIR_NAME))

        # When
        docs_root = support.load_module("read_gate").default_docs_root()

        # Then
        self.assertEqual(expected, os.path.realpath(docs_root))
        self.assertTrue(os.path.isdir(docs_root))


if __name__ == "__main__":
    unittest.main()

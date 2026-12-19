"""Tests for loading the Harness Gate read ledger and formatting the hook output."""
from pathlib import Path
import os
import sys
import unittest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
if TESTS_DIR not in sys.path:
    sys.path.insert(0, TESTS_DIR)

import gate_test_support as support  # noqa: E402


class HandleReadGateTest(support.GateTestCase):
    def test_instruction_edit_reports_the_authoring_path_and_skill(self):
        output = self.handle_read(support.pre_edit("AGENTS.md"))

        self.assert_pre_tool_use_output(output, "deny")
        reason = output["hookSpecificOutput"]["permissionDecisionReason"]
        self.assertIn("\n- " + self.docs_path("SKILL_AUTHORING.md"), reason)
        self.assertIn("harness-gate:check-instruction-and-plugin-changes", reason)

    def test_non_edit_tools_have_no_read_gate_decision(self):
        events = (
            support.pre_bash("javap -c Foo"),
            support.pre_agent("general-purpose"),
            support.pre_skill("code-review"),
            support.pre_exit_plan_mode(),
        )
        for event in events:
            with self.subTest(tool=event["tool_name"]):
                self.assertIsNone(self.handle_read(event))


class DefaultDocsRootTest(unittest.TestCase):
    def test_default_docs_root_points_at_the_packaged_authoring_guide(self):
        root = Path(support.load_module("read_gate").default_docs_root())

        self.assertEqual(Path(support.REPO_ROOT, support.DOCS_DIR_NAME).resolve(), root.resolve())
        self.assertTrue((root / "SKILL_AUTHORING.md").is_file())

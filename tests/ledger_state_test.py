"""Tests for `ledger_state`: the pure functions that turn events into ledger entries and entries into state.

State is opaque, so the fold is observed through the decisions that read it.
"""
import copy
import os
import sys
import unittest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
if TESTS_DIR not in sys.path:
    sys.path.insert(0, TESTS_DIR)

import gate_test_support as support  # noqa: E402

JAVA_FILE = "/work/project/src/Service.java"
NOTES_FILE = "/work/project/docs/notes.md"
CODE_GUIDES = ("CODE_STYLE.md", "CLEAN_ARCHITECTURE.md")
REDUCTION_SKILL = "engineering-writing:architectural-reduction-review"

REVIEW_SKILLS = ("code-review", "security-review", "engineering:code-review", "off-platform-core:code-review")


class LedgerEntriesTest(support.GateTestCase):
    def entries_of(self, event):
        return support.load_module("ledger_state").ledger_entries(event)

    def test_given_a_read_event_when_entries_are_built_then_one_read_entry_holds_the_path(self):
        # Given
        event = support.post_read(NOTES_FILE)

        # When
        entries = self.entries_of(event)

        # Then
        self.assertEqual([{"kind": "read", "path": NOTES_FILE}], entries)

    def test_given_a_subagent_read_event_when_entries_are_built_then_the_entry_is_the_same(self):
        # Given
        event = support.post_read(NOTES_FILE, actor=support.SUBAGENT)

        # When
        entries = self.entries_of(event)

        # Then
        self.assertEqual([{"kind": "read", "path": NOTES_FILE}], entries)

    def test_given_a_non_review_skill_call_when_entries_are_built_then_only_a_skill_entry_is_made(self):
        # Given
        event = support.post_skill("mattpocock-skills:tdd")

        # When
        entries = self.entries_of(event)

        # Then
        self.assertEqual([{"kind": "skill", "name": "mattpocock-skills:tdd"}], entries)

    def test_given_review_skill_calls_when_entries_are_built_then_a_skill_and_a_review_entry_are_made(self):
        # Given each non-exempt review skill
        for skill in REVIEW_SKILLS:
            with self.subTest(skill=skill):
                event = support.post_skill(skill)

                # When
                entries = self.entries_of(event)

                # Then
                self.assertEqual(2, len(entries))
                self.assertIn({"kind": "skill", "name": skill}, entries)
                self.assertIn({"kind": "review", "prompt_id": support.PROMPT_ID}, entries)

    def test_given_the_exempt_standards_review_when_entries_are_built_then_only_a_skill_entry_is_made(self):
        # Given
        event = support.post_skill("mattpocock-skills:code-review")

        # When
        entries = self.entries_of(event)

        # Then
        self.assertEqual([{"kind": "skill", "name": "mattpocock-skills:code-review"}], entries)

    def test_given_a_report_findings_call_when_entries_are_built_then_an_unreview_entry_names_the_turn(self):
        # Given
        event = support.post_report_findings(prompt_id=support.OTHER_PROMPT_ID)

        # When
        entries = self.entries_of(event)

        # Then
        self.assertEqual([{"kind": "unreview", "prompt_id": support.OTHER_PROMPT_ID}], entries)

    def test_given_a_typed_non_review_command_when_entries_are_built_then_only_a_skill_entry_is_made(self):
        # Given
        event = support.slash_command(REDUCTION_SKILL)

        # When
        entries = self.entries_of(event)

        # Then
        self.assertEqual([{"kind": "skill", "name": REDUCTION_SKILL}], entries)

    def test_given_typed_review_commands_when_entries_are_built_then_a_skill_and_a_review_entry_are_made(self):
        # Given each non-exempt review command
        for command in REVIEW_SKILLS:
            with self.subTest(command=command):
                event = support.slash_command(command)

                # When
                entries = self.entries_of(event)

                # Then
                self.assertEqual(2, len(entries))
                self.assertIn({"kind": "skill", "name": command}, entries)
                self.assertIn({"kind": "review", "prompt_id": support.PROMPT_ID}, entries)

    def test_given_the_typed_exempt_review_command_when_entries_are_built_then_only_a_skill_entry_is_made(self):
        # Given
        event = support.slash_command("mattpocock-skills:code-review")

        # When
        entries = self.entries_of(event)

        # Then
        self.assertEqual([{"kind": "skill", "name": "mattpocock-skills:code-review"}], entries)

    def test_given_an_expansion_that_is_not_a_slash_command_when_entries_are_built_then_there_are_none(self):
        # Given
        event = support.slash_command("code-review", expansion_type="mcp_prompt")

        # When
        entries = self.entries_of(event)

        # Then
        self.assertEqual([], entries)

    def test_given_a_post_tool_use_of_an_untracked_tool_when_entries_are_built_then_there_are_none(self):
        # Given
        event = support.post_bash("ls -l")

        # When
        entries = self.entries_of(event)

        # Then
        self.assertEqual([], entries)

    def test_given_an_event_when_entries_are_built_then_the_event_is_left_unchanged(self):
        # Given
        event = support.post_skill("code-review", actor=support.SUBAGENT)
        original = copy.deepcopy(event)

        # When
        self.entries_of(event)

        # Then
        self.assertEqual(original, event)


class StateFromEntriesTest(support.GateTestCase):
    def test_given_entries_from_two_ledgers_when_state_is_built_from_both_then_both_sets_of_reads_count(self):
        # Given
        ledger_state = support.load_module("ledger_state")
        first_ledger = ledger_state.ledger_entries(self.docs_reads("CODE_STYLE.md")[0])
        second_ledger = ledger_state.ledger_entries(self.docs_reads("CLEAN_ARCHITECTURE.md")[0])
        event = support.pre_edit(JAVA_FILE, actor=support.FORK)

        # When
        state = ledger_state.state_from_entries(first_ledger + second_ledger)
        decision = support.load_module("read_gate").decide_read_gate(event, state, self.docs_root)

        # Then
        self.assertIsNone(decision)

    def test_given_no_entries_when_state_is_built_then_nothing_counts_as_read(self):
        # Given
        ledger_state = support.load_module("ledger_state")
        event = support.pre_edit(JAVA_FILE, actor=support.SUBAGENT)

        # When
        state = ledger_state.state_from_entries([])
        decision = support.load_module("read_gate").decide_read_gate(event, state, self.docs_root)

        # Then
        self.assert_denied_naming(decision, *self.docs_paths(*CODE_GUIDES))

    def test_given_a_skill_entry_for_the_reduction_review_when_state_is_built_then_plan_mode_may_exit(self):
        # Given
        ledger_state = support.load_module("ledger_state")
        entries = ledger_state.ledger_entries(support.post_skill(REDUCTION_SKILL))
        event = support.pre_exit_plan_mode()

        # When
        state = ledger_state.state_from_entries(entries)
        decision = support.load_module("read_gate").decide_read_gate(event, state, self.docs_root)

        # Then
        self.assertIsNone(decision)

    def test_given_a_review_entry_without_an_unreview_entry_when_state_is_built_then_the_stop_needs_the_heading(self):
        # Given
        ledger_state = support.load_module("ledger_state")
        entries = ledger_state.ledger_entries(support.post_skill("code-review"))
        event = support.stop_event("Findings: none.")

        # When
        state = ledger_state.state_from_entries(entries)
        decision = support.load_module("review_heading").decide_review_heading(event, state)

        # Then
        self.assert_decision(decision, "block")


if __name__ == "__main__":
    unittest.main()

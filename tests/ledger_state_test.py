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

INSTRUCTION_FILE = "/work/project/AGENTS.md"
NOTES_FILE = "/work/project/docs/notes.md"
AUTHORING_GUIDES = ("SKILL_AUTHORING.md",)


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

    def test_given_a_post_tool_use_of_an_untracked_tool_when_entries_are_built_then_there_are_none(self):
        # Given
        event = support.post_bash("ls -l")

        # When
        entries = self.entries_of(event)

        # Then
        self.assertEqual([], entries)

    def test_given_an_event_when_entries_are_built_then_the_event_is_left_unchanged(self):
        # Given
        event = support.post_read(NOTES_FILE, actor=support.SUBAGENT)
        original = copy.deepcopy(event)

        # When
        self.entries_of(event)

        # Then
        self.assertEqual(original, event)


class StateFromEntriesTest(support.GateTestCase):
    def test_given_no_entries_when_state_is_built_then_nothing_counts_as_read(self):
        # Given
        ledger_state = support.load_module("ledger_state")
        event = support.pre_edit(INSTRUCTION_FILE, actor=support.SUBAGENT)

        # When
        state = ledger_state.state_from_entries([])
        decision = support.load_module("read_gate").decide_read_gate(event, state, self.docs_root)

        # Then
        self.assert_denied_naming(decision, *self.docs_paths(*AUTHORING_GUIDES))

if __name__ == "__main__":
    unittest.main()

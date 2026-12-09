"""Tests for `record.handle_record`: it appends the ledger entries for an event and never returns a decision."""
import os
import sys
import unittest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
if TESTS_DIR not in sys.path:
    sys.path.insert(0, TESTS_DIR)

import gate_test_support as support  # noqa: E402

NOTES_FILE = "/work/project/docs/notes.md"
JAVA_FILE = "/work/project/src/Service.java"


def events_with_entries():
    return (
        support.post_read(NOTES_FILE),
        support.post_read(NOTES_FILE, actor=support.SUBAGENT),
        support.post_skill("engineering:code-review"),
        support.post_background_review(),
        support.post_skill("mattpocock-skills:tdd"),
        support.slash_command("code-review"),
    )


def events_without_entries():
    return (
        support.post_bash("ls -l"),
        support.post_other_tool("Grep"),
        support.slash_command("code-review", expansion_type="mcp_prompt"),
        support.pre_edit(JAVA_FILE),
        support.stop_event("Done."),
    )


class HandleRecordTest(support.GateTestCase):
    def test_given_a_main_thread_read_when_recorded_then_nothing_is_returned_and_the_main_ledger_gets_the_entry(self):
        # Given
        event = support.post_read(NOTES_FILE)

        # When
        outputs = self.record(event)

        # Then
        self.assertEqual([None], outputs)
        self.assertEqual([{"kind": "read", "path": NOTES_FILE}], self.ledger_entries_on_disk("main"))

    def test_given_a_review_skill_call_when_recorded_then_skill_and_review_entries_are_appended(self):
        # Given
        event = support.post_skill("engineering:code-review")

        # When
        self.record(event)

        # Then
        entries = self.ledger_entries_on_disk("main")
        self.assertEqual(2, len(entries))
        self.assertIn({"kind": "skill", "name": "engineering:code-review"}, entries)
        self.assertIn({"kind": "review"}, entries)

    def test_given_a_background_review_skill_call_when_recorded_then_the_review_entry_holds_the_task_id(self):
        # Given
        event = support.post_background_review()

        # When
        self.record(event)

        # Then
        entries = self.ledger_entries_on_disk("main")
        self.assertEqual(2, len(entries))
        self.assertIn({"kind": "skill", "name": "code-review"}, entries)
        self.assertIn({"kind": "review", "task_id": support.REVIEW_TASK_ID}, entries)

    def test_given_a_report_findings_call_when_recorded_then_nothing_is_returned_and_nothing_is_written(self):
        # Given
        event = support.post_report_findings()

        # When
        outputs = self.record(event)

        # Then
        self.assertEqual([None], outputs)
        self.assertEqual([], support.files_under(self.ledger_root))

    def test_given_a_subagent_report_findings_call_when_recorded_then_nothing_is_returned_and_nothing_is_written(self):
        # Given
        event = support.post_report_findings(actor=support.SUBAGENT)

        # When
        outputs = self.record(event)

        # Then
        self.assertEqual([None], outputs)
        self.assertEqual([], support.files_under(self.ledger_root))

    def test_given_a_recorded_review_when_a_report_findings_call_is_recorded_then_the_ledger_is_unchanged(self):
        # Given
        self.record(support.post_skill("engineering:code-review"))
        before = self.ledger_entries_on_disk("main")
        event = support.post_report_findings()

        # When
        outputs = self.record(event)

        # Then
        self.assertEqual([None], outputs)
        self.assertEqual(before, self.ledger_entries_on_disk("main"))

    def test_given_a_typed_review_command_with_no_guides_read_when_recorded_then_it_is_recorded_and_not_denied(self):
        # Given
        event = support.slash_command("engineering:code-review")

        # When
        outputs = self.record(event)

        # Then
        self.assertEqual([None], outputs)
        entries = self.ledger_entries_on_disk("main")
        self.assertIn({"kind": "skill", "name": "engineering:code-review"}, entries)
        self.assertIn({"kind": "review"}, entries)

    def test_given_events_that_produce_entries_when_recorded_then_nothing_is_returned(self):
        for event in events_with_entries():
            with self.subTest(event=event["hook_event_name"] + ":" + str(event.get("tool_name"))):
                # When
                outputs = self.record(event)

                # Then
                self.assertEqual([None], outputs)

    def test_given_events_that_produce_no_entries_when_recorded_then_nothing_is_returned_and_nothing_is_written(self):
        for event in events_without_entries():
            with self.subTest(event=event["hook_event_name"] + ":" + str(event.get("tool_name"))):
                # When
                outputs = self.record(event)

                # Then
                self.assertEqual([None], outputs)
                self.assertEqual([], support.files_under(self.ledger_root))


if __name__ == "__main__":
    unittest.main()

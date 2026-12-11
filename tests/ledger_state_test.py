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


def review_calls_without_a_task_id():
    """Skill calls that open a review but give no usable agent id, each under the name of what is unusable."""
    plain = support.post_skill("code-review")
    background = support.background_review_response()
    return {
        "no tool_response": plain,
        "a null tool_response": dict(plain, tool_response=None),
        "a text tool_response": support.post_skill("code-review", tool_response="Running in the background"),
        "a list tool_response": support.post_skill("code-review", tool_response=[background]),
        "a response without an agent id": support.post_skill(
            "code-review", tool_response=support.foreground_review_response()
        ),
        "an empty agent id": support.post_skill("code-review", tool_response=dict(background, agentId="")),
        "a null agent id": support.post_skill("code-review", tool_response=dict(background, agentId=None)),
        "an agent id that is a number": support.post_skill("code-review", tool_response=dict(background, agentId=7)),
        "an agent id that is a list": support.post_skill(
            "code-review", tool_response=dict(background, agentId=[support.REVIEW_TASK_ID])
        ),
    }


def report_findings_calls_after_a_review():
    """A background review followed by a ReportFindings call, each under the name of where the call sits."""
    review = support.post_background_review()
    return {
        "in the same turn": [review, support.post_report_findings()],
        "in another turn": [review, support.post_report_findings(prompt_id=support.OTHER_PROMPT_ID)],
    }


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
                self.assertIn({"kind": "review"}, entries)

    def test_given_a_background_review_skill_call_when_entries_are_built_then_the_review_entry_holds_the_task_id(self):
        # Given each non-exempt review skill, launched in the background
        for skill in REVIEW_SKILLS:
            with self.subTest(skill=skill):
                event = support.post_skill(skill, tool_response=support.background_review_response())

                # When
                entries = self.entries_of(event)

                # Then
                self.assertEqual(2, len(entries))
                self.assertIn({"kind": "skill", "name": skill}, entries)
                self.assertIn({"kind": "review", "task_id": support.REVIEW_TASK_ID}, entries)

    def test_given_a_headless_review_response_with_an_agent_id_when_entries_are_built_then_the_task_id_is_kept(self):
        # Given
        response = support.foreground_review_response("a8750b7a6b4c7ddd0")
        event = support.post_skill("code-review", tool_response=response)

        # When
        entries = self.entries_of(event)

        # Then
        self.assertIn({"kind": "review", "task_id": "a8750b7a6b4c7ddd0"}, entries)

    def test_given_a_review_call_without_a_usable_agent_id_when_entries_are_built_then_the_review_has_no_task_id(self):
        for name, event in review_calls_without_a_task_id().items():
            with self.subTest(response=name):
                # When
                entries = self.entries_of(event)

                # Then
                self.assertCountEqual([{"kind": "skill", "name": "code-review"}, {"kind": "review"}], entries)

    def test_given_a_review_call_in_a_later_turn_when_entries_are_built_then_no_entry_carries_a_prompt_id(self):
        # Given
        event = support.post_background_review(prompt_id=support.OTHER_PROMPT_ID)

        # When
        entries = self.entries_of(event)

        # Then
        self.assertIn({"kind": "review", "task_id": support.REVIEW_TASK_ID}, entries)
        self.assertFalse(any("prompt_id" in entry for entry in entries))

    def test_given_the_exempt_standards_review_when_entries_are_built_then_only_a_skill_entry_is_made(self):
        # Given
        event = support.post_skill("mattpocock-skills:code-review")

        # When
        entries = self.entries_of(event)

        # Then
        self.assertEqual([{"kind": "skill", "name": "mattpocock-skills:code-review"}], entries)

    def test_given_the_exempt_standards_review_in_the_background_when_entries_are_built_then_no_review_entry_is_made(
        self,
    ):
        # Given
        event = support.post_skill("mattpocock-skills:code-review", tool_response=support.background_review_response())

        # When
        entries = self.entries_of(event)

        # Then
        self.assertEqual([{"kind": "skill", "name": "mattpocock-skills:code-review"}], entries)

    def test_given_a_report_findings_call_when_entries_are_built_then_there_are_none(self):
        # Given
        event = support.post_report_findings()

        # When
        entries = self.entries_of(event)

        # Then
        self.assertEqual([], entries)

    def test_given_a_subagent_report_findings_call_when_entries_are_built_then_there_are_none(self):
        # Given
        event = support.post_report_findings(actor=support.SUBAGENT)

        # When
        entries = self.entries_of(event)

        # Then
        self.assertEqual([], entries)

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
                self.assertIn({"kind": "review"}, entries)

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
        response = support.background_review_response()
        event = support.post_skill("code-review", actor=support.SUBAGENT, tool_response=response)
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

        # When engineering-writing is unavailable, so the heading is the only requirement
        state = ledger_state.state_from_entries(entries)
        decision = support.load_module("review_heading").decide_review_heading(
            event, state, engineering_writing_available=False
        )

        # Then
        self.assert_decision(decision, "block")

    def test_given_two_open_reviews_when_a_report_findings_call_follows_then_each_review_keeps_its_task_id(self):
        # Given each review's task is the one that is running
        ledger_state = support.load_module("ledger_state")
        usage = [
            support.post_background_review(),
            support.post_background_review(support.OTHER_TASK_ID, prompt_id=support.OTHER_PROMPT_ID),
            support.post_report_findings(prompt_id=support.THIRD_PROMPT_ID),
        ]
        state = self.state_after(*usage)
        for task_id in (support.REVIEW_TASK_ID, support.OTHER_TASK_ID):
            with self.subTest(running_task=task_id):
                # When
                is_running = ledger_state.open_review_is_running(state, [support.running_task(task_id)])

                # Then
                self.assertTrue(is_running)


class ReviewIsOpenTest(support.GateTestCase):
    def is_open_after(self, *events):
        ledger_state = support.load_module("ledger_state")
        return ledger_state.review_is_open(self.state_after(*events))

    def is_open_in(self, entries):
        ledger_state = support.load_module("ledger_state")
        return ledger_state.review_is_open(ledger_state.state_from_entries(entries))

    def closing_entry(self):
        """The entry the Stop hook appends when it closes a review."""
        return support.load_module("ledger_state").unreview_entry()

    def test_given_no_entries_when_asked_then_no_review_is_open(self):
        # When
        is_open = self.is_open_after()

        # Then
        self.assertFalse(is_open)

    def test_given_a_review_with_no_task_id_when_asked_then_a_review_is_open(self):
        # Given
        review = support.post_skill("code-review")

        # When
        is_open = self.is_open_after(review)

        # Then
        self.assertTrue(is_open)

    def test_given_a_background_review_when_asked_then_a_review_is_open(self):
        # Given
        review = support.post_background_review()

        # When
        is_open = self.is_open_after(review)

        # Then
        self.assertTrue(is_open)

    def test_given_a_typed_review_command_when_asked_then_a_review_is_open(self):
        # Given
        review = support.slash_command("code-review")

        # When
        is_open = self.is_open_after(review)

        # Then
        self.assertTrue(is_open)

    def test_given_only_non_review_calls_when_asked_then_no_review_is_open(self):
        # Given
        usage = [support.post_skill("mattpocock-skills:tdd"), support.post_skill("mattpocock-skills:code-review")]

        # When
        is_open = self.is_open_after(*usage)

        # Then
        self.assertFalse(is_open)

    def test_given_a_review_and_a_later_unreview_entry_when_asked_then_no_review_is_open(self):
        # Given
        entries = self.entries_after(support.post_background_review()) + [self.closing_entry()]

        # When
        is_open = self.is_open_in(entries)

        # Then
        self.assertFalse(is_open)

    def test_given_an_unreview_entry_before_the_review_when_asked_then_the_review_is_open(self):
        # Given
        entries = [self.closing_entry()] + self.entries_after(support.post_background_review())

        # When
        is_open = self.is_open_in(entries)

        # Then
        self.assertTrue(is_open)

    def test_given_two_reviews_and_one_later_unreview_entry_when_asked_then_no_review_is_open(self):
        # Given
        reviews = self.entries_after(
            support.post_background_review(),
            support.post_background_review(support.OTHER_TASK_ID, prompt_id=support.OTHER_PROMPT_ID),
        )
        entries = reviews + [self.closing_entry()]

        # When
        is_open = self.is_open_in(entries)

        # Then
        self.assertFalse(is_open)

    def test_given_a_review_after_an_unreview_entry_that_closed_an_earlier_one_when_asked_then_a_review_is_open(self):
        # Given
        first_review = self.entries_after(support.post_background_review())
        later_review = self.entries_after(
            support.post_background_review(support.OTHER_TASK_ID, prompt_id=support.OTHER_PROMPT_ID)
        )
        entries = first_review + [self.closing_entry()] + later_review

        # When
        is_open = self.is_open_in(entries)

        # Then
        self.assertTrue(is_open)

    def test_given_a_review_and_a_later_report_findings_call_when_asked_then_the_review_is_still_open(self):
        # Given a background review and a ReportFindings call in each position after it
        for position, usage in report_findings_calls_after_a_review().items():
            with self.subTest(report_findings=position):
                # When
                is_open = self.is_open_after(*usage)

                # Then
                self.assertTrue(is_open)

    def test_given_open_reviews_with_and_without_task_ids_when_the_state_is_built_then_it_is_hashable(self):
        # Given
        usage = [
            support.post_background_review(),
            support.post_skill("code-review", prompt_id=support.OTHER_PROMPT_ID),
        ]

        # When
        state = self.state_after(*usage)

        # Then
        self.assertIsInstance(hash(state), int)


if __name__ == "__main__":
    unittest.main()

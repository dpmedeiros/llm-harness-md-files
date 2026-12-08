"""Tests for `review_heading`: the Stop rule that a review reply carries the clean code section."""
import os
import sys
import unittest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
if TESTS_DIR not in sys.path:
    sys.path.insert(0, TESTS_DIR)

import gate_test_support as support  # noqa: E402

HEADING = support.HEADING
BLOCKING_REVIEW_SKILLS = ("code-review", "security-review", "engineering:code-review", "off-platform-core:code-review")


class DecideReviewHeadingTest(support.GateTestCase):
    def test_given_a_review_in_the_turn_when_the_reply_lacks_the_heading_then_it_is_blocked_naming_the_section(self):
        # Given
        review = support.post_skill("engineering:code-review")
        event = support.stop_event("Findings: none.")

        # When
        decision = self.decide_heading(event, after=[review])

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
                decision = self.decide_heading(event, after=[review])

                # Then
                self.assert_decision(decision, "block")

    def test_given_a_review_in_the_turn_when_the_reply_has_the_heading_then_it_is_not_blocked(self):
        # Given
        review = support.post_skill("engineering:code-review")
        event = support.stop_event("Findings: none.\n\n" + HEADING + "\n- Nothing to flag.\n")

        # When
        decision = self.decide_heading(event, after=[review])

        # Then
        self.assertIsNone(decision)

    def test_given_a_reply_with_only_part_of_the_heading_when_a_review_ran_then_it_is_blocked(self):
        # Given
        review = support.post_skill("code-review")
        event = support.stop_event("## Clean code\n- Nothing to flag.")

        # When
        decision = self.decide_heading(event, after=[review])

        # Then
        self.assert_decision(decision, "block")

    def test_given_the_stop_hook_is_already_active_when_a_review_reply_lacks_the_heading_then_it_is_not_blocked(self):
        # Given
        review = support.post_skill("code-review")
        event = support.stop_event("Findings: none.", stop_hook_active=True)

        # When
        decision = self.decide_heading(event, after=[review])

        # Then
        self.assertIsNone(decision)

    def test_given_a_review_in_an_earlier_turn_when_a_later_turn_stops_then_it_is_not_blocked(self):
        # Given
        review = support.post_skill("code-review", prompt_id=support.PROMPT_ID)
        event = support.stop_event("Done.", prompt_id=support.OTHER_PROMPT_ID)

        # When
        decision = self.decide_heading(event, after=[review])

        # Then
        self.assertIsNone(decision)

    def test_given_findings_were_reported_through_the_tool_after_the_review_when_stopping_then_it_is_not_blocked(self):
        # Given
        usage = [support.post_skill("code-review"), support.post_report_findings()]
        event = support.stop_event("Reported through the findings tool.")

        # When
        decision = self.decide_heading(event, after=usage)

        # Then
        self.assertIsNone(decision)

    def test_given_findings_were_reported_before_the_review_when_stopping_then_it_is_blocked(self):
        # Given
        usage = [support.post_report_findings(), support.post_skill("code-review")]
        event = support.stop_event("Done.")

        # When
        decision = self.decide_heading(event, after=usage)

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
        decision = self.decide_heading(event, after=usage)

        # Then
        self.assert_decision(decision, "block")

    def test_given_the_exempt_standards_review_when_the_reply_lacks_the_heading_then_it_is_not_blocked(self):
        # Given
        review = support.post_skill("mattpocock-skills:code-review")
        event = support.stop_event("Standards and spec findings.")

        # When
        decision = self.decide_heading(event, after=[review])

        # Then
        self.assertIsNone(decision)

    def test_given_a_typed_review_command_when_the_reply_lacks_the_heading_then_it_is_blocked(self):
        # Given
        typed_command = support.slash_command("code-review")
        event = support.stop_event("Findings: none.")

        # When
        decision = self.decide_heading(event, after=[typed_command])

        # Then
        self.assert_decision(decision, "block")

    def test_given_the_typed_exempt_review_command_when_the_reply_lacks_the_heading_then_it_is_not_blocked(self):
        # Given
        typed_command = support.slash_command("mattpocock-skills:code-review")
        event = support.stop_event("Standards and spec findings.")

        # When
        decision = self.decide_heading(event, after=[typed_command])

        # Then
        self.assertIsNone(decision)

    def test_given_a_non_review_skill_when_stopping_without_the_heading_then_it_is_not_blocked(self):
        # Given
        usage = [support.post_skill("mattpocock-skills:tdd"), support.post_skill("engineering:architecture")]
        event = support.stop_event("Done.")

        # When
        decision = self.decide_heading(event, after=usage)

        # Then
        self.assertIsNone(decision)

    def test_given_no_skill_was_used_when_stopping_without_the_heading_then_it_is_not_blocked(self):
        # Given
        event = support.stop_event("Done.")

        # When
        decision = self.decide_heading(event)

        # Then
        self.assertIsNone(decision)


class HandleReviewHeadingTest(support.GateTestCase):
    def test_given_a_review_without_the_heading_when_the_main_thread_stops_then_the_hook_output_blocks(self):
        # Given
        self.record(support.post_skill("engineering:code-review"))
        event = support.stop_event("Findings: none.")

        # When
        output = self.handle_heading(event)

        # Then
        self.assert_stop_block_output(output)

    def test_given_a_review_with_the_heading_when_the_main_thread_stops_then_it_is_not_blocked(self):
        # Given
        self.record(support.post_skill("engineering:code-review"))
        event = support.stop_event("Findings: none.\n\n" + HEADING + "\n- Nothing to flag.")

        # When
        output = self.handle_heading(event)

        # Then
        self.assertIsNone(output)

    def test_given_a_review_in_an_earlier_turn_when_a_later_turn_stops_then_it_is_not_blocked_by_the_hook(self):
        # Given
        self.record(support.post_skill("engineering:code-review", prompt_id=support.PROMPT_ID))
        event = support.stop_event("Done.", prompt_id=support.OTHER_PROMPT_ID)

        # When
        output = self.handle_heading(event)

        # Then
        self.assertIsNone(output)

    def test_given_the_stop_hook_is_already_active_when_a_review_reply_lacks_the_heading_then_the_hook_is_silent(self):
        # Given
        self.record(support.post_skill("engineering:code-review"))
        event = support.stop_event("Findings: none.", stop_hook_active=True)

        # When
        output = self.handle_heading(event)

        # Then
        self.assertIsNone(output)

    def test_given_findings_reported_through_the_tool_after_a_review_when_stopping_then_it_is_not_blocked(self):
        # Given
        self.record(support.post_skill("engineering:code-review"), support.post_report_findings())
        event = support.stop_event("Reported through the findings tool.")

        # When
        output = self.handle_heading(event)

        # Then
        self.assertIsNone(output)

    def test_given_a_typed_review_command_without_the_heading_when_the_main_thread_stops_then_it_is_blocked(self):
        # Given
        self.record(support.slash_command("code-review"))
        event = support.stop_event("Findings: none.")

        # When
        output = self.handle_heading(event)

        # Then
        self.assert_stop_block_output(output)

    def test_given_the_exempt_standards_review_without_the_heading_when_stopping_then_it_is_not_blocked(self):
        # Given
        self.record(support.post_skill("mattpocock-skills:code-review"))
        event = support.stop_event("Standards and spec findings.")

        # When
        output = self.handle_heading(event)

        # Then
        self.assertIsNone(output)

    def test_given_a_review_run_by_a_subagent_when_the_main_thread_stops_then_only_main_entries_count(self):
        # Given
        self.record(support.post_skill("engineering:code-review", actor=support.SUBAGENT))
        event = support.stop_event("Done.")

        # When
        output = self.handle_heading(event)

        # Then
        self.assertIsNone(output)

    def test_given_no_ledger_for_the_session_when_the_main_thread_stops_then_it_is_not_blocked(self):
        # Given
        event = support.stop_event("Done.")

        # When
        output = self.handle_heading(event)

        # Then
        self.assertIsNone(output)


if __name__ == "__main__":
    unittest.main()

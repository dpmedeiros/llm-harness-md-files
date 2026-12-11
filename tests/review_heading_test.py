"""Tests for `review_heading`: the Stop rule that a review reply carries the clean code section.

A review stays open from the call that opened it until the first Stop that finds its task no longer running. That Stop
checks the reply for the heading and closes the review with an `unreview` entry, so the same review is never blocked
twice. A review launched in the background is still running at the Stop that ends its launching turn, and its findings
arrive in a later turn. A `ReportFindings` call changes none of this: it writes no entry, so a review reported through
that tool is checked at its Stop like any other.

The checking Stop also needs the engineering-writing skill: the main ledger must record a call to it after the latest
review entry, compared by the name's last segment. A call recorded only before that review does not count. The Stop is
allowed only when the reply has the section and that call follows the review, and the block reason names what is
missing.

The skill call is required only when engineering-writing is installed under the Claude config directory. When it is
not, the check is the heading alone, and the block reason does not mention engineering-writing.

A reply has the section when one of its lines is the heading and nothing else but trailing spaces, tabs or a carriage
return. A line ends at a newline, so a carriage return that is not followed by one does not end it. A reply that only
mentions the heading text, in a sentence, a list item, a quote or inline code, does not.
"""
import os
import sys
import unittest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
if TESTS_DIR not in sys.path:
    sys.path.insert(0, TESTS_DIR)

import gate_test_support as support  # noqa: E402

HEADING = support.HEADING
UNREVIEW = {"kind": "unreview"}
BLOCKING_REVIEW_SKILLS = ("code-review", "security-review", "engineering:code-review", "off-platform-core:code-review")
LAUNCH_MESSAGE = "The review is running in the background."
FINDINGS_MESSAGE = "The review found one bug."
NO_FINDINGS_MESSAGE = "Findings: none."
# The final message of a real session that closed a review without the section: a sentence, not a heading line.
CAPTURED_MENTION = "I left out the `" + HEADING + "` section, as you asked."
REPLY_WITH_HEADING = FINDINGS_MESSAGE + "\n\n" + HEADING + "\n- Nothing to flag."
ENGINEERING_WRITING = support.ENGINEERING_WRITING
# Names whose last segment is the engineering-writing skill: plugin-qualified, bare, and under another plugin.
ENGINEERING_WRITING_NAMES = (support.ENGINEERING_WRITING_SKILL, "engineering-writing", "foo:engineering-writing")


def launching_stop(stop_hook_active=False):
    """The Stop that ends the turn that launched a background review, while its task is still running."""
    return support.stop_event(LAUNCH_MESSAGE, stop_hook_active, background_tasks=[support.running_task()])


def findings_stop(message=FINDINGS_MESSAGE, stop_hook_active=False, running=()):
    """The Stop that ends the turn that delivers the findings: a new prompt id, and only `running` tasks left."""
    return support.stop_event(
        message, stop_hook_active, prompt_id=support.OTHER_PROMPT_ID, background_tasks=list(running)
    )


def background_tasks_that_do_not_show_the_review_running():
    """Values of `background_tasks` in which the review's task does not count as running, malformed or not."""
    task_id = support.REVIEW_TASK_ID
    return {
        "a string": "running",
        "null": None,
        "a number": 7,
        "a dict instead of a list": {"id": task_id, "status": "running"},
        "items that are not dicts": ["running", None, 7, [task_id]],
        "an item without an id": [{"status": "running"}],
        "an item without a status": [{"id": task_id}],
        "an id that is not a string": [{"id": [task_id], "status": "running"}],
        "a task that is no longer running": [{"id": task_id, "status": "completed"}],
        "an empty list": [],
    }


def report_findings_calls_around_a_review():
    """A review, a ReportFindings call and the Stop that follows, each under the name of where the call sits."""
    message = "Reported through the findings tool."
    return {
        "after the review": (
            [support.post_skill("code-review"), support.post_report_findings()],
            support.stop_event(message),
        ),
        "before the review": (
            [support.post_report_findings(), support.post_skill("code-review")],
            support.stop_event(message),
        ),
        "in another turn than the review's, which stops": (
            [
                support.post_skill("code-review", prompt_id=support.PROMPT_ID),
                support.post_report_findings(prompt_id=support.OTHER_PROMPT_ID),
            ],
            support.stop_event(message, prompt_id=support.PROMPT_ID),
        ),
        "in the later turn that delivers a background review's findings": (
            [support.post_background_review(), support.post_report_findings(prompt_id=support.OTHER_PROMPT_ID)],
            findings_stop(message),
        ),
    }


def replies_with_the_heading_on_a_line_of_its_own():
    """Replies in which some line is the heading and nothing else but trailing spaces, tabs or a carriage return."""
    findings = NO_FINDINGS_MESSAGE
    nothing_to_flag = "- Nothing to flag."
    return {
        "as the whole reply": HEADING,
        "on the first line": HEADING + "\n" + nothing_to_flag,
        "after a blank first line": "\n" + HEADING + "\n" + nothing_to_flag,
        "in the middle of a longer reply": findings + "\n\n" + HEADING + "\n" + nothing_to_flag + "\n\nDone.",
        "on the last line, with no newline after it": findings + "\n\n" + HEADING,
        "after a sentence that mentions it": CAPTURED_MENTION + "\n\n" + HEADING + "\n" + nothing_to_flag,
        "followed by trailing spaces": findings + "\n\n" + HEADING + "   \n" + nothing_to_flag,
        "followed by trailing tabs": findings + "\n\n" + HEADING + "\t\t\n" + nothing_to_flag,
        "followed by spaces and tabs mixed": findings + "\n\n" + HEADING + " \t \t",
        "followed by a carriage return": findings + "\n\n" + HEADING + "\r",
        "in text with CRLF line endings": findings + "\r\n\r\n" + HEADING + "\r\n" + nothing_to_flag + "\r\n",
    }


def replies_without_the_heading_on_a_line_of_its_own():
    """Replies that carry the heading text, or a near miss of it, and have no line that is the heading."""
    findings = NO_FINDINGS_MESSAGE
    return {
        "a sentence that mentions it": "I left out the " + HEADING + " section, as you asked.",
        "a sentence between other lines": findings + "\n\n" + CAPTURED_MENTION + "\n\nDone.",
        "inline code on a line of its own": "`" + HEADING + "`",
        "a blockquote": findings + "\n\n> " + HEADING + "\n> - Nothing to flag.",
        "a blockquote with no space after the marker": ">" + HEADING,
        "a dashed bullet": "- " + HEADING,
        "a starred bullet": "* " + HEADING,
        "a numbered item": "1. " + HEADING,
        "words before it on the line": "See " + HEADING,
        "words after it on the line": HEADING + " notes",
        "a space before it": " " + HEADING,
        "a deeper heading": "#" + HEADING,
        "a shallower heading": HEADING[1:],
        "no space after the hashes": HEADING.replace("## ", "##", 1),
        "title case": HEADING.title().replace(" And ", " and "),
        "lower case": HEADING.lower(),
        "a no-break space after it": HEADING + " ",
        "a carriage return inside the line before it": "x\r" + HEADING,
        "a carriage return inside the line after it": HEADING + "\rnotes",
    }


def stops_without_reply_text():
    """Stop events whose `last_assistant_message` is empty, absent or null, each under its name."""
    missing = support.stop_event("")
    del missing["last_assistant_message"]
    return {
        "an empty message": support.stop_event(""),
        "a missing last_assistant_message": missing,
        "a None value": support.stop_event(None),
    }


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
        # Given a review followed by the engineering-writing skill
        usage = [support.post_skill("engineering:code-review"), support.post_engineering_writing()]
        event = support.stop_event("Findings: none.\n\n" + HEADING + "\n- Nothing to flag.\n")

        # When
        decision = self.decide_heading(event, after=usage)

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

    def test_given_a_review_in_an_earlier_turn_when_a_later_turn_stops_without_the_heading_then_it_is_blocked(self):
        # Given a review with no task id, opened in the first turn and never closed
        review = support.post_skill("code-review", prompt_id=support.PROMPT_ID)
        event = support.stop_event("Done.", prompt_id=support.OTHER_PROMPT_ID)

        # When
        decision = self.decide_heading(event, after=[review])

        # Then
        self.assert_decision(decision, "block")

    def test_given_a_report_findings_call_around_a_review_when_the_reply_lacks_the_heading_then_it_is_blocked(self):
        # Given a ReportFindings call in each position around a review, none of which closes it
        for position, (usage, event) in report_findings_calls_around_a_review().items():
            with self.subTest(report_findings=position):
                # When
                decision = self.decide_heading(event, after=usage)

                # Then
                self.assert_decision(decision, "block")
                self.assertIn(HEADING, decision.reason)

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


class DecideBackgroundReviewTest(support.GateTestCase):
    def test_given_a_background_review_when_its_launching_turn_stops_with_the_task_running_then_it_is_not_blocked(self):
        # Given
        review = support.post_background_review()
        event = launching_stop()

        # When
        decision = self.decide_heading(event, after=[review])

        # Then
        self.assertIsNone(decision)

    def test_given_a_background_review_when_the_findings_turn_stops_without_the_heading_then_it_is_blocked(self):
        # Given the findings turn, with a new prompt id and no running task
        review = support.post_background_review()
        event = findings_stop()

        # When
        decision = self.decide_heading(event, after=[review])

        # Then
        self.assert_decision(decision, "block")
        self.assertIn(HEADING, decision.reason)

    def test_given_a_background_review_when_the_findings_turn_stops_with_the_heading_then_it_is_not_blocked(self):
        # Given the findings turn invoked the engineering-writing skill
        usage = [support.post_background_review(), support.post_engineering_writing(prompt_id=support.OTHER_PROMPT_ID)]
        event = findings_stop(FINDINGS_MESSAGE + "\n\n" + HEADING + "\n- Nothing to flag.")

        # When
        decision = self.decide_heading(event, after=usage)

        # Then
        self.assertIsNone(decision)

    def test_given_an_unrelated_task_is_running_when_the_findings_turn_stops_without_the_heading_then_it_is_blocked(
        self,
    ):
        # Given a running task whose id is not the review's
        review = support.post_background_review()
        event = findings_stop(running=[support.running_task(support.OTHER_TASK_ID)])

        # When
        decision = self.decide_heading(event, after=[review])

        # Then
        self.assert_decision(decision, "block")

    def test_given_the_review_task_runs_beside_an_unrelated_one_when_the_turn_stops_then_it_is_not_blocked(self):
        # Given
        review = support.post_background_review()
        running = [support.running_task(support.OTHER_TASK_ID), support.running_task()]
        event = support.stop_event(LAUNCH_MESSAGE, background_tasks=running)

        # When
        decision = self.decide_heading(event, after=[review])

        # Then
        self.assertIsNone(decision)

    def test_given_background_tasks_that_do_not_show_the_review_running_when_the_findings_turn_stops_then_blocked(self):
        # Given, for each value, a review whose task cannot be found running in it
        review = support.post_background_review()
        for name, value in background_tasks_that_do_not_show_the_review_running().items():
            with self.subTest(background_tasks=name):
                event = findings_stop()
                event["background_tasks"] = value

                # When
                decision = self.decide_heading(event, after=[review])

                # Then
                self.assert_decision(decision, "block")

    def test_given_no_background_tasks_field_when_the_findings_turn_stops_then_the_review_is_checked(self):
        # Given
        review = support.post_background_review()
        event = support.stop_event(FINDINGS_MESSAGE, prompt_id=support.OTHER_PROMPT_ID)

        # When
        decision = self.decide_heading(event, after=[review])

        # Then
        self.assert_decision(decision, "block")

    def test_given_junk_beside_the_running_review_task_when_the_turn_stops_then_it_is_not_blocked(self):
        # Given
        review = support.post_background_review()
        running = ["junk", None, {"id": support.REVIEW_TASK_ID}, support.running_task()]
        event = support.stop_event(LAUNCH_MESSAGE, background_tasks=running)

        # When
        decision = self.decide_heading(event, after=[review])

        # Then
        self.assertIsNone(decision)

    def test_given_a_review_without_a_task_id_when_an_unrelated_task_is_running_then_it_is_blocked(self):
        # Given a typed review command, which has no task id to match against the running tasks
        typed_command = support.slash_command("code-review")
        event = findings_stop("Findings: none.", running=[support.running_task(support.OTHER_TASK_ID)])

        # When
        decision = self.decide_heading(event, after=[typed_command])

        # Then
        self.assert_decision(decision, "block")


class DecideHeadingLineTest(support.GateTestCase):
    def test_given_a_reply_that_mentions_the_heading_in_inline_code_when_a_review_ran_then_it_is_blocked(self):
        # Given the final message that closed a real review without the section
        review = support.post_skill("code-review")
        event = support.stop_event(CAPTURED_MENTION)

        # When
        decision = self.decide_heading(event, after=[review])

        # Then
        self.assert_decision(decision, "block")
        self.assertIn(HEADING, decision.reason)

    def test_given_a_reply_with_the_heading_on_a_line_of_its_own_when_a_review_ran_then_it_is_not_blocked(self):
        # Given a review followed by the engineering-writing skill, and each reply in which one line is the heading
        usage = [support.post_skill("code-review"), support.post_engineering_writing()]
        for name, reply in replies_with_the_heading_on_a_line_of_its_own().items():
            with self.subTest(heading=name):
                event = support.stop_event(reply)

                # When
                decision = self.decide_heading(event, after=usage)

                # Then
                self.assertIsNone(decision)

    def test_given_a_reply_without_the_heading_on_a_line_of_its_own_when_a_review_ran_then_it_is_blocked(self):
        # Given each reply that has the heading text or a near miss, and no line that is the heading
        review = support.post_skill("code-review")
        for name, reply in replies_without_the_heading_on_a_line_of_its_own().items():
            with self.subTest(heading=name):
                event = support.stop_event(reply)

                # When
                decision = self.decide_heading(event, after=[review])

                # Then
                self.assert_decision(decision, "block")
                self.assertIn(HEADING, decision.reason)

    def test_given_a_stop_without_reply_text_when_a_review_ran_then_it_is_blocked(self):
        # Given a review and each way a Stop can carry no reply text
        review = support.post_skill("code-review")
        for name, event in stops_without_reply_text().items():
            with self.subTest(reply=name):
                # When
                decision = self.decide_heading(event, after=[review])

                # Then
                self.assert_decision(decision, "block")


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
        # Given a review followed by the engineering-writing skill
        self.record(support.post_skill("engineering:code-review"), support.post_engineering_writing())
        event = support.stop_event("Findings: none.\n\n" + HEADING + "\n- Nothing to flag.")

        # When
        output = self.handle_heading(event)

        # Then
        self.assertIsNone(output)

    def test_given_a_review_in_an_earlier_turn_when_a_later_turn_stops_without_the_heading_then_the_hook_blocks(self):
        # Given a review with no task id, opened in the first turn and never closed
        self.record(support.post_skill("engineering:code-review", prompt_id=support.PROMPT_ID))
        event = support.stop_event("Done.", prompt_id=support.OTHER_PROMPT_ID)

        # When
        output = self.handle_heading(event)

        # Then
        self.assert_stop_block_output(output)

    def test_given_the_stop_hook_is_already_active_when_a_review_reply_lacks_the_heading_then_the_hook_is_silent(self):
        # Given
        self.record(support.post_skill("engineering:code-review"))
        event = support.stop_event("Findings: none.", stop_hook_active=True)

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


class HandleBackgroundReviewTest(support.GateTestCase):
    def main_ledger(self):
        return self.ledger_entries_on_disk("main")

    def test_given_a_background_review_when_the_launching_turn_stops_with_the_task_running_then_nothing_is_appended(
        self,
    ):
        # Given
        self.record(support.post_background_review())
        before = self.main_ledger()
        event = launching_stop()

        # When
        output = self.handle_heading(event)

        # Then
        self.assertIsNone(output)
        self.assertEqual(before, self.main_ledger())

    def test_given_a_background_review_when_the_launching_stop_hook_is_active_then_nothing_is_appended(self):
        # Given
        self.record(support.post_background_review())
        before = self.main_ledger()
        event = launching_stop(stop_hook_active=True)

        # When
        output = self.handle_heading(event)

        # Then
        self.assertIsNone(output)
        self.assertEqual(before, self.main_ledger())

    def test_given_a_background_review_when_the_findings_turn_stops_without_the_heading_then_it_blocks_and_closes(self):
        # Given
        self.record(support.post_background_review())
        before = self.main_ledger()
        event = findings_stop()

        # When
        output = self.handle_heading(event)

        # Then
        self.assert_stop_block_output(output)
        self.assertEqual(before + [UNREVIEW], self.main_ledger())

    def test_given_the_findings_stop_was_blocked_when_the_turn_stops_again_then_the_hook_is_silent(self):
        # Given the findings turn was blocked once, which closed the review
        self.record(support.post_background_review())
        self.assert_stop_block_output(self.handle_heading(findings_stop()))
        before = self.main_ledger()
        event = findings_stop()

        # When
        output = self.handle_heading(event)

        # Then
        self.assertIsNone(output)
        self.assertEqual(before, self.main_ledger())

    def test_given_a_background_review_when_the_findings_turn_stops_with_the_heading_then_it_closes_the_review(self):
        # Given the findings turn invoked the engineering-writing skill
        self.record(
            support.post_background_review(), support.post_engineering_writing(prompt_id=support.OTHER_PROMPT_ID)
        )
        before = self.main_ledger()
        event = findings_stop(FINDINGS_MESSAGE + "\n\n" + HEADING + "\n- Nothing to flag.")

        # When
        output = self.handle_heading(event)

        # Then
        self.assertIsNone(output)
        self.assertEqual(before + [UNREVIEW], self.main_ledger())

    def test_given_an_unrelated_task_is_running_when_the_findings_turn_stops_then_the_hook_blocks_and_closes(self):
        # Given
        self.record(support.post_background_review())
        before = self.main_ledger()
        event = findings_stop(running=[support.running_task(support.OTHER_TASK_ID)])

        # When
        output = self.handle_heading(event)

        # Then
        self.assert_stop_block_output(output)
        self.assertEqual(before + [UNREVIEW], self.main_ledger())

    def test_given_a_typed_review_command_when_the_main_thread_stops_without_the_heading_then_it_blocks_and_closes(
        self,
    ):
        # Given a review with no task id
        self.record(support.slash_command("code-review"))
        before = self.main_ledger()
        event = support.stop_event("Findings: none.")

        # When
        output = self.handle_heading(event)

        # Then
        self.assert_stop_block_output(output)
        self.assertEqual(before + [UNREVIEW], self.main_ledger())

    def test_given_a_typed_review_command_was_blocked_when_the_turn_stops_again_then_the_hook_is_silent(self):
        # Given the first Stop was blocked, which closed the review
        self.record(support.slash_command("code-review"))
        self.assert_stop_block_output(self.handle_heading(support.stop_event("Findings: none.")))
        event = support.stop_event("Findings: none.")

        # When
        output = self.handle_heading(event)

        # Then
        self.assertIsNone(output)

    def test_given_a_foreground_skill_call_when_the_main_thread_stops_without_the_heading_then_it_blocks_and_closes(
        self,
    ):
        # Given a review whose response has no task id
        self.record(support.post_skill("code-review", tool_response=support.foreground_review_response()))
        before = self.main_ledger()
        event = support.stop_event("Findings: none.", background_tasks=[])

        # When
        output = self.handle_heading(event)

        # Then
        self.assert_stop_block_output(output)
        self.assertEqual(before + [UNREVIEW], self.main_ledger())

    def test_given_a_headless_review_whose_task_id_is_not_running_when_its_turn_stops_then_it_blocks_and_closes(self):
        # Given the captured headless shape: an agent id in the response, and no running tasks at the Stop
        response = support.foreground_review_response("a8750b7a6b4c7ddd0")
        self.record(support.post_skill("code-review", tool_response=response))
        before = self.main_ledger()
        event = support.stop_event("Findings: none.", background_tasks=[])

        # When
        output = self.handle_heading(event)

        # Then
        self.assert_stop_block_output(output)
        self.assertEqual(before + [UNREVIEW], self.main_ledger())

    def test_given_findings_reported_through_the_tool_when_the_stop_lacks_the_heading_then_it_blocks_and_closes(self):
        # Given a review and a ReportFindings call, neither of which wrote an unreview entry
        self.record(support.post_skill("code-review"), support.post_report_findings())
        before = self.main_ledger()
        event = support.stop_event("Reported through the findings tool.")

        # When
        output = self.handle_heading(event)

        # Then
        self.assert_stop_block_output(output)
        self.assertEqual(before + [UNREVIEW], self.main_ledger())

    def test_given_findings_reported_through_the_tool_when_the_stop_has_the_heading_then_it_closes_the_review(self):
        # Given a review, the engineering-writing skill and a ReportFindings call
        self.record(
            support.post_skill("code-review"), support.post_engineering_writing(), support.post_report_findings()
        )
        before = self.main_ledger()
        event = support.stop_event("Reported through the findings tool.\n\n" + HEADING + "\n- Nothing to flag.")

        # When
        output = self.handle_heading(event)

        # Then
        self.assertIsNone(output)
        self.assertEqual(before + [UNREVIEW], self.main_ledger())

    def test_given_findings_reported_through_the_tool_and_the_stop_blocked_when_it_stops_again_then_it_is_silent(self):
        # Given the first Stop was blocked, which closed the review
        self.record(support.post_skill("code-review"), support.post_report_findings())
        self.assert_stop_block_output(self.handle_heading(support.stop_event("Reported through the findings tool.")))
        before = self.main_ledger()
        event = support.stop_event("Reported through the findings tool.")

        # When
        output = self.handle_heading(event)

        # Then
        self.assertIsNone(output)
        self.assertEqual(before, self.main_ledger())

    def test_given_a_background_review_and_findings_reported_through_the_tool_when_the_findings_turn_stops_then_blocks(
        self,
    ):
        # Given the findings turn reports through the tool, with the review's task no longer running
        self.record(
            support.post_background_review(), support.post_report_findings(prompt_id=support.OTHER_PROMPT_ID)
        )
        before = self.main_ledger()
        event = findings_stop("Reported through the findings tool.")

        # When
        output = self.handle_heading(event)

        # Then
        self.assert_stop_block_output(output)
        self.assertEqual(before + [UNREVIEW], self.main_ledger())

    def test_given_two_open_reviews_when_a_turn_stops_twice_without_the_heading_then_one_unreview_closes_both(self):
        # Given two background reviews launched in different turns, neither running, and the first Stop blocked
        self.record(
            support.post_background_review(),
            support.post_background_review(support.OTHER_TASK_ID, prompt_id=support.OTHER_PROMPT_ID),
        )
        before = self.main_ledger()
        event = support.stop_event(FINDINGS_MESSAGE, prompt_id=support.THIRD_PROMPT_ID, background_tasks=[])
        self.handle_heading(event)

        # When
        output = self.handle_heading(event)

        # Then
        self.assertIsNone(output)
        self.assertEqual(before + [UNREVIEW], self.main_ledger())

    def test_given_two_reviews_in_one_turn_when_one_task_still_runs_then_the_hook_is_silent_and_appends_nothing(self):
        # Given two background reviews launched in the same turn, one of them finished
        self.record(support.post_background_review(), support.post_background_review(support.OTHER_TASK_ID))
        before = self.main_ledger()
        event = support.stop_event(LAUNCH_MESSAGE, background_tasks=[support.running_task(support.OTHER_TASK_ID)])

        # When
        output = self.handle_heading(event)

        # Then
        self.assertIsNone(output)
        self.assertEqual(before, self.main_ledger())

    def test_given_the_stop_hook_is_active_when_the_review_task_is_done_then_the_hook_is_silent_and_closes_it(self):
        # Given
        self.record(support.post_background_review())
        before = self.main_ledger()
        event = findings_stop(stop_hook_active=True)

        # When
        output = self.handle_heading(event)

        # Then
        self.assertIsNone(output)
        self.assertEqual(before + [UNREVIEW], self.main_ledger())

    def test_given_no_review_in_the_ledger_when_the_main_thread_stops_then_nothing_is_appended(self):
        # Given a ledger that holds a skill call but no review
        self.record(support.post_skill("mattpocock-skills:tdd"))
        before = self.main_ledger()
        event = support.stop_event("Done.", background_tasks=[])

        # When
        output = self.handle_heading(event)

        # Then
        self.assertIsNone(output)
        self.assertEqual(before, self.main_ledger())

    def test_given_the_ledger_cannot_be_written_when_a_finished_review_stops_then_the_write_error_propagates(self):
        # Given a review that is open and finished, in a ledger file that is read-only
        self.record(support.post_background_review())
        self.make_read_only(self.ledger_file("main"))
        event = findings_stop()

        # When and then: the hook neither returns a block nor swallows the error
        with self.assertRaises(OSError):
            self.handle_heading(event)


class HandleHeadingLineTest(support.GateTestCase):
    def open_a_review(self):
        """Start from a ledger that holds one open review followed by the engineering-writing skill, and nothing else.

        The skill call keeps these cases about the heading line alone, whatever an earlier case wrote.
        """
        self.reset_ledger()
        self.record(support.post_skill("code-review"), support.post_engineering_writing())

    def main_ledger(self):
        return self.ledger_entries_on_disk("main")

    def test_given_a_reply_that_mentions_the_heading_in_inline_code_when_the_turn_stops_then_it_blocks_and_closes(
        self,
    ):
        # Given the final message that closed a real review without the section
        self.open_a_review()
        before = self.main_ledger()
        event = support.stop_event(CAPTURED_MENTION)

        # When
        output = self.handle_heading(event)

        # Then
        self.assert_stop_block_output(output)
        self.assertEqual(before + [UNREVIEW], self.main_ledger())

    def test_given_a_reply_with_the_heading_on_a_line_of_its_own_when_the_turn_stops_then_it_closes_the_review(
        self,
    ):
        # Given each reply in which one line is the heading
        for name, reply in replies_with_the_heading_on_a_line_of_its_own().items():
            with self.subTest(heading=name):
                self.open_a_review()
                before = self.main_ledger()
                event = support.stop_event(reply)

                # When
                output = self.handle_heading(event)

                # Then
                self.assertIsNone(output)
                self.assertEqual(before + [UNREVIEW], self.main_ledger())

    def test_given_a_reply_without_the_heading_on_a_line_of_its_own_when_the_turn_stops_then_it_blocks_and_closes(
        self,
    ):
        # Given each reply that has the heading text or a near miss, and no line that is the heading
        for name, reply in replies_without_the_heading_on_a_line_of_its_own().items():
            with self.subTest(heading=name):
                self.open_a_review()
                before = self.main_ledger()
                event = support.stop_event(reply)

                # When
                output = self.handle_heading(event)

                # Then
                self.assert_stop_block_output(output)
                self.assertEqual(before + [UNREVIEW], self.main_ledger())

    def test_given_a_stop_without_reply_text_when_the_turn_stops_then_it_blocks_and_closes(self):
        # Given each way a Stop can carry no reply text
        for name, event in stops_without_reply_text().items():
            with self.subTest(reply=name):
                self.open_a_review()
                before = self.main_ledger()

                # When
                output = self.handle_heading(event)

                # Then
                self.assert_stop_block_output(output)
                self.assertEqual(before + [UNREVIEW], self.main_ledger())


class DecideEngineeringWritingTest(support.GateTestCase):
    def test_given_no_engineering_writing_after_the_review_when_the_reply_has_the_heading_then_it_is_blocked(self):
        # Given
        review = support.post_skill("code-review")
        event = support.stop_event(REPLY_WITH_HEADING)

        # When
        decision = self.decide_heading(event, after=[review])

        # Then
        self.assert_decision(decision, "block")
        self.assertIn(ENGINEERING_WRITING, decision.reason)

    def test_given_engineering_writing_only_before_the_review_when_the_reply_has_the_heading_then_it_is_blocked(self):
        # Given an engineering-writing call earlier in the session than the review
        usage = [support.post_engineering_writing(), support.post_skill("code-review")]
        event = support.stop_event(REPLY_WITH_HEADING)

        # When
        decision = self.decide_heading(event, after=usage)

        # Then
        self.assert_decision(decision, "block")
        self.assertIn(ENGINEERING_WRITING, decision.reason)

    def test_given_engineering_writing_between_two_reviews_when_the_reply_has_the_heading_then_it_is_blocked(self):
        # Given an engineering-writing call after the first review and before the latest one
        usage = [
            support.post_skill("code-review"),
            support.post_engineering_writing(),
            support.post_skill("security-review"),
        ]
        event = support.stop_event(REPLY_WITH_HEADING)

        # When
        decision = self.decide_heading(event, after=usage)

        # Then
        self.assert_decision(decision, "block")
        self.assertIn(ENGINEERING_WRITING, decision.reason)

    def test_given_engineering_writing_after_the_review_when_the_reply_has_the_heading_then_it_is_not_blocked(self):
        # Given each name whose last segment is the engineering-writing skill, called after the review
        for name in ENGINEERING_WRITING_NAMES:
            with self.subTest(skill=name):
                usage = [support.post_skill("code-review"), support.post_engineering_writing(name)]
                event = support.stop_event(REPLY_WITH_HEADING)

                # When
                decision = self.decide_heading(event, after=usage)

                # Then
                self.assertIsNone(decision)

    def test_given_engineering_writing_before_and_after_the_review_when_the_reply_has_the_heading_then_not_blocked(
        self,
    ):
        # Given
        usage = [
            support.post_engineering_writing(),
            support.post_skill("code-review"),
            support.post_engineering_writing(),
        ]
        event = support.stop_event(REPLY_WITH_HEADING)

        # When
        decision = self.decide_heading(event, after=usage)

        # Then
        self.assertIsNone(decision)

    def test_given_a_skill_that_only_contains_the_name_after_the_review_when_the_reply_has_the_heading_then_blocked(
        self,
    ):
        # Given a skill whose last segment is not the engineering-writing skill's name
        usage = [support.post_skill("code-review"), support.post_skill("engineering-writing:writing-review")]
        event = support.stop_event(REPLY_WITH_HEADING)

        # When
        decision = self.decide_heading(event, after=usage)

        # Then
        self.assert_decision(decision, "block")
        self.assertIn(ENGINEERING_WRITING, decision.reason)

    def test_given_neither_engineering_writing_nor_the_heading_when_a_review_ran_then_the_reason_names_both(self):
        # Given
        review = support.post_skill("code-review")
        event = support.stop_event(FINDINGS_MESSAGE)

        # When
        decision = self.decide_heading(event, after=[review])

        # Then
        self.assert_decision(decision, "block")
        self.assertIn(ENGINEERING_WRITING, decision.reason)
        self.assertIn(HEADING, decision.reason)

    def test_given_engineering_writing_after_the_review_when_the_reply_lacks_the_heading_then_it_names_the_heading(
        self,
    ):
        # Given
        usage = [support.post_skill("code-review"), support.post_engineering_writing()]
        event = support.stop_event(FINDINGS_MESSAGE)

        # When
        decision = self.decide_heading(event, after=usage)

        # Then
        self.assert_decision(decision, "block")
        self.assertIn(HEADING, decision.reason)

    def test_given_a_background_review_when_the_findings_turn_has_the_heading_but_no_engineering_writing_then_blocked(
        self,
    ):
        # Given the findings turn, with the review's task no longer running
        review = support.post_background_review()
        event = findings_stop(REPLY_WITH_HEADING)

        # When
        decision = self.decide_heading(event, after=[review])

        # Then
        self.assert_decision(decision, "block")
        self.assertIn(ENGINEERING_WRITING, decision.reason)

    def test_given_a_background_review_still_running_when_no_engineering_writing_was_invoked_then_it_is_not_blocked(
        self,
    ):
        # Given the launching turn's Stop, with the review's task still running
        review = support.post_background_review()
        event = launching_stop()

        # When
        decision = self.decide_heading(event, after=[review])

        # Then
        self.assertIsNone(decision)

    def test_given_the_stop_hook_is_already_active_when_no_engineering_writing_followed_the_review_then_not_blocked(
        self,
    ):
        # Given
        review = support.post_skill("code-review")
        event = support.stop_event(REPLY_WITH_HEADING, stop_hook_active=True)

        # When
        decision = self.decide_heading(event, after=[review])

        # Then
        self.assertIsNone(decision)

    def test_given_the_exempt_standards_review_when_no_engineering_writing_was_invoked_then_it_is_not_blocked(self):
        # Given
        review = support.post_skill("mattpocock-skills:code-review")
        event = support.stop_event("Standards and spec findings.")

        # When
        decision = self.decide_heading(event, after=[review])

        # Then
        self.assertIsNone(decision)


class HandleEngineeringWritingTest(support.GateTestCase):
    def main_ledger(self):
        return self.ledger_entries_on_disk("main")

    def test_given_no_engineering_writing_after_the_review_when_the_reply_has_the_heading_then_it_blocks_and_closes(
        self,
    ):
        # Given
        self.record(support.post_skill("engineering:code-review"))
        before = self.main_ledger()
        event = support.stop_event(REPLY_WITH_HEADING)

        # When
        output = self.handle_heading(event)

        # Then
        self.assert_stop_block_naming(output, ENGINEERING_WRITING)
        self.assertEqual(before + [UNREVIEW], self.main_ledger())

    def test_given_engineering_writing_only_before_the_review_when_the_reply_has_the_heading_then_it_blocks(self):
        # Given an engineering-writing call recorded earlier in the session than the review
        self.record(support.post_engineering_writing(), support.post_skill("code-review"))
        before = self.main_ledger()
        event = support.stop_event(REPLY_WITH_HEADING)

        # When
        output = self.handle_heading(event)

        # Then
        self.assert_stop_block_naming(output, ENGINEERING_WRITING)
        self.assertEqual(before + [UNREVIEW], self.main_ledger())

    def test_given_neither_engineering_writing_nor_the_heading_when_the_turn_stops_then_the_reason_names_both(self):
        # Given
        self.record(support.post_skill("code-review"))
        event = support.stop_event(FINDINGS_MESSAGE)

        # When
        output = self.handle_heading(event)

        # Then
        self.assert_stop_block_naming(output, ENGINEERING_WRITING, HEADING)

    def test_given_engineering_writing_run_by_a_subagent_when_the_main_thread_stops_then_it_blocks(self):
        # Given a main-thread review whose engineering-writing call was made by a subagent
        self.record(support.post_skill("code-review"), support.post_engineering_writing(actor=support.SUBAGENT))
        event = support.stop_event(REPLY_WITH_HEADING)

        # When
        output = self.handle_heading(event)

        # Then
        self.assert_stop_block_naming(output, ENGINEERING_WRITING)

    def test_given_engineering_writing_after_the_review_when_the_reply_has_the_heading_then_it_closes_the_review(self):
        # Given
        self.record(support.post_skill("code-review"), support.post_engineering_writing())
        before = self.main_ledger()
        event = support.stop_event(REPLY_WITH_HEADING)

        # When
        output = self.handle_heading(event)

        # Then
        self.assertIsNone(output)
        self.assertEqual(before + [UNREVIEW], self.main_ledger())

    def test_given_a_background_review_when_the_findings_turn_lacks_engineering_writing_then_it_blocks_and_closes(
        self,
    ):
        # Given
        self.record(support.post_background_review())
        before = self.main_ledger()
        event = findings_stop(REPLY_WITH_HEADING)

        # When
        output = self.handle_heading(event)

        # Then
        self.assert_stop_block_naming(output, ENGINEERING_WRITING)
        self.assertEqual(before + [UNREVIEW], self.main_ledger())

    def test_given_the_engineering_writing_stop_was_blocked_when_the_turn_stops_again_then_the_hook_is_silent(self):
        # Given the first Stop was blocked for the missing skill call, which closed the review
        self.record(support.post_skill("code-review"))
        self.assert_stop_block_naming(self.handle_heading(support.stop_event(REPLY_WITH_HEADING)), ENGINEERING_WRITING)
        before = self.main_ledger()
        event = support.stop_event(REPLY_WITH_HEADING)

        # When
        output = self.handle_heading(event)

        # Then
        self.assertIsNone(output)
        self.assertEqual(before, self.main_ledger())

    def test_given_the_stop_hook_is_active_when_no_engineering_writing_followed_the_review_then_silent_and_closes(
        self,
    ):
        # Given
        self.record(support.post_skill("code-review"))
        before = self.main_ledger()
        event = support.stop_event(REPLY_WITH_HEADING, stop_hook_active=True)

        # When
        output = self.handle_heading(event)

        # Then
        self.assertIsNone(output)
        self.assertEqual(before + [UNREVIEW], self.main_ledger())


class DecideWithoutEngineeringWritingTest(support.GateTestCase):
    def test_given_engineering_writing_unavailable_when_the_reply_has_the_heading_then_it_is_not_blocked(self):
        # Given a review with no engineering-writing call after it
        review = support.post_skill("code-review")
        event = support.stop_event(REPLY_WITH_HEADING)

        # When
        decision = self.decide_heading(event, after=[review], engineering_writing_available=False)

        # Then
        self.assertIsNone(decision)

    def test_given_engineering_writing_unavailable_when_the_reply_lacks_the_heading_then_only_the_heading_is_named(
        self,
    ):
        # Given
        review = support.post_skill("code-review")
        event = support.stop_event(FINDINGS_MESSAGE)

        # When
        decision = self.decide_heading(event, after=[review], engineering_writing_available=False)

        # Then
        self.assert_decision(decision, "block")
        self.assertIn(HEADING, decision.reason)
        self.assertNotIn(ENGINEERING_WRITING, decision.reason)

    def test_given_engineering_writing_unavailable_when_a_background_findings_turn_has_the_heading_then_not_blocked(
        self,
    ):
        # Given the findings turn, with the review's task no longer running
        review = support.post_background_review()
        event = findings_stop(REPLY_WITH_HEADING)

        # When
        decision = self.decide_heading(event, after=[review], engineering_writing_available=False)

        # Then
        self.assertIsNone(decision)

    def test_given_engineering_writing_available_when_the_reply_has_the_heading_but_no_skill_call_then_it_is_blocked(
        self,
    ):
        # Given the same review and reply as the unavailable case
        review = support.post_skill("code-review")
        event = support.stop_event(REPLY_WITH_HEADING)

        # When
        decision = self.decide_heading(event, after=[review], engineering_writing_available=True)

        # Then
        self.assert_decision(decision, "block")
        self.assertIn(ENGINEERING_WRITING, decision.reason)


class HandleWithoutEngineeringWritingTest(support.GateTestCase):
    def main_ledger(self):
        return self.ledger_entries_on_disk("main")

    def config_without_engineering_writing(self):
        config_dir = self.new_config_dir("config-without-engineering-writing")
        support.write_installed_plugins(config_dir, support.OTHER_PLUGIN_KEY)
        return config_dir

    def test_given_engineering_writing_not_installed_when_the_reply_has_the_heading_then_it_closes_the_review(self):
        # Given a review with no engineering-writing call after it
        self.record(support.post_skill("code-review"))
        before = self.main_ledger()
        event = support.stop_event(REPLY_WITH_HEADING)

        # When
        output = self.handle_heading(event, self.config_without_engineering_writing())

        # Then
        self.assertIsNone(output)
        self.assertEqual(before + [UNREVIEW], self.main_ledger())

    def test_given_engineering_writing_not_installed_when_the_reply_lacks_the_heading_then_it_blocks_and_closes(self):
        # Given
        self.record(support.post_skill("code-review"))
        before = self.main_ledger()
        event = support.stop_event(FINDINGS_MESSAGE)

        # When
        output = self.handle_heading(event, self.config_without_engineering_writing())

        # Then
        self.assert_stop_block_output(output)
        self.assertNotIn(ENGINEERING_WRITING, output["reason"])
        self.assertEqual(before + [UNREVIEW], self.main_ledger())

    def test_given_an_empty_config_dir_when_the_reply_has_the_heading_then_it_is_not_blocked(self):
        # Given a config directory with no plugins file and no standalone skills
        self.record(support.post_skill("code-review"))
        event = support.stop_event(REPLY_WITH_HEADING)

        # When
        output = self.handle_heading(event, self.new_config_dir("empty-config"))

        # Then
        self.assertIsNone(output)

    def test_given_a_malformed_installed_plugins_file_when_the_reply_has_the_heading_then_it_is_not_blocked(self):
        # Given a plugins file that cannot be parsed, which counts as engineering-writing not installed
        config_dir = self.new_config_dir("malformed-config")
        support.write_installed_plugins_text(config_dir, "not json {")
        self.record(support.post_skill("code-review"))
        event = support.stop_event(REPLY_WITH_HEADING)

        # When
        output = self.handle_heading(event, config_dir)

        # Then
        self.assertIsNone(output)

    def test_given_the_standalone_skill_installed_when_the_reply_has_the_heading_but_no_skill_call_then_it_blocks(
        self,
    ):
        # Given engineering-writing installed as a standalone skill, beside a malformed plugins file
        config_dir = self.new_config_dir("standalone-config")
        support.write_installed_plugins_text(config_dir, "not json {")
        support.write_standalone_skill(config_dir, ENGINEERING_WRITING)
        self.record(support.post_skill("code-review"))
        event = support.stop_event(REPLY_WITH_HEADING)

        # When
        output = self.handle_heading(event, config_dir)

        # Then
        self.assert_stop_block_naming(output, ENGINEERING_WRITING)


if __name__ == "__main__":
    unittest.main()

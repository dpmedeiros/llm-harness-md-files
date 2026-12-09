"""Round trips through the real scripts: `record.py` logs an event, and a gate script reads the log in a new process.

Every script runs as a subprocess with TMPDIR pointed at a temporary directory, so they find each other's ledger the
way they do when Claude Code starts them.
"""
import os
import sys
import unittest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
if TESTS_DIR not in sys.path:
    sys.path.insert(0, TESTS_DIR)

import gate_test_support as support  # noqa: E402

SKILL_FILE = "/work/project/skills/x/SKILL.md"
RUBY_FILE = "/work/project/src/service.rb"
REAL_DOCS_ROOT = os.path.join(support.REPO_ROOT, support.DOCS_DIR_NAME)
CODE_GUIDES = ("CODE_STYLE.md", "CLEAN_ARCHITECTURE.md")
EVERY_GUIDE = ("CODE_STYLE.md", "CLEAN_ARCHITECTURE.md", "CLEAN_CODE.md")


def guide_reads(*names, actor=support.MAIN):
    return [support.post_read(os.path.join(REAL_DOCS_ROOT, name), actor) for name in names]


class RecordThenGateTest(support.ScriptTestCase):
    def record_all(self, events):
        for event in events:
            self.assert_silent(self.run_script_on("record.py", event))

    def test_given_an_edit_denied_before_the_guide_read_when_the_read_is_recorded_then_read_gate_stays_silent(self):
        # Given a main-thread edit of a skill document, denied while the authoring guide is unread
        edit = support.pre_edit(SKILL_FILE)
        self.assert_denied_by(self.run_script_on("read_gate.py", edit), "SKILL_AUTHORING.md")

        # When the read is recorded and the edit is tried again
        self.record_all(guide_reads("SKILL_AUTHORING.md"))
        result = self.run_script_on("read_gate.py", edit)

        # Then
        self.assert_silent(result)

    def test_given_a_subagent_edit_denied_before_the_code_guides_when_they_are_recorded_then_it_is_allowed(self):
        # Given a subagent edit of a Ruby file, denied while the code guides are unread
        edit = support.pre_edit(RUBY_FILE, actor=support.SUBAGENT)
        self.assert_denied_by(self.run_script_on("read_gate.py", edit), "CODE_STYLE.md")

        # When the subagent's reads are recorded and the edit is tried again
        self.record_all(guide_reads(*CODE_GUIDES, actor=support.SUBAGENT))
        result = self.run_script_on("read_gate.py", edit)

        # Then
        self.assert_silent(result)

    def test_given_a_review_skill_recorded_when_the_reply_lacks_the_heading_then_review_heading_blocks_the_stop(self):
        # Given
        self.record_all([support.post_skill("engineering:code-review")])
        stop = support.stop_event("Findings: none.")

        # When
        result = self.run_script_on("review_heading.py", stop)

        # Then
        output = self.output_of(result)
        self.assertEqual("block", output["decision"])
        self.assertIn(support.HEADING, output["reason"])

    def test_given_a_review_skill_recorded_when_the_reply_has_the_heading_then_review_heading_stays_silent(self):
        # Given
        self.record_all([support.post_skill("engineering:code-review")])
        stop = support.stop_event("Findings: none.\n\n" + support.HEADING + "\n- Nothing to flag.")

        # When
        result = self.run_script_on("review_heading.py", stop)

        # Then
        self.assert_silent(result)

    def test_given_a_background_review_recorded_when_its_launching_turn_stops_then_review_heading_stays_silent(self):
        # Given the launching turn's Stop, with the review's task still running
        self.record_all([support.post_background_review()])
        stop = support.stop_event(
            "The review is running in the background.", background_tasks=[support.running_task()]
        )

        # When
        result = self.run_script_on("review_heading.py", stop)

        # Then
        self.assert_silent(result)

    def test_given_a_background_review_recorded_when_the_findings_turn_stops_then_review_heading_blocks_it(self):
        # Given the findings turn's Stop: a new prompt id, and the task is no longer running
        self.record_all([support.post_background_review()])
        stop = support.stop_event("The review found one bug.", prompt_id=support.OTHER_PROMPT_ID, background_tasks=[])

        # When
        result = self.run_script_on("review_heading.py", stop)

        # Then
        self.assert_blocked_stop(result)

    def test_given_a_review_blocked_by_review_heading_when_the_same_turn_stops_again_then_the_script_stays_silent(self):
        # Given a first Stop that was blocked, which the script recorded as closing the review
        self.record_all([support.post_skill("engineering:code-review")])
        stop = support.stop_event("Findings: none.")
        self.run_script_on("review_heading.py", stop)

        # When
        result = self.run_script_on("review_heading.py", stop)

        # Then
        self.assert_silent(result)

    def test_given_findings_reported_through_the_tool_when_the_reply_lacks_the_heading_then_review_heading_blocks(self):
        # Given a review followed by a ReportFindings call, both run through record.py
        self.record_all([support.post_skill("engineering:code-review"), support.post_report_findings()])
        stop = support.stop_event("Reported through the findings tool.")

        # When
        result = self.run_script_on("review_heading.py", stop)

        # Then
        self.assert_blocked_stop(result)

    def test_given_findings_reported_through_the_tool_and_the_stop_blocked_when_it_stops_again_then_it_is_silent(self):
        # Given a first Stop that was blocked, which the script recorded as closing the review
        self.record_all([support.post_skill("engineering:code-review"), support.post_report_findings()])
        stop = support.stop_event("Reported through the findings tool.")
        self.assert_blocked_stop(self.run_script_on("review_heading.py", stop))

        # When
        result = self.run_script_on("review_heading.py", stop)

        # Then
        self.assert_silent(result)

    def test_given_a_ledger_that_cannot_be_written_when_the_findings_turn_stops_then_review_heading_fails_open(self):
        # Given a finished background review in a read-only ledger, so closing it fails
        self.record_all([support.post_background_review()])
        self.make_read_only(self.default_ledger_file("main"))
        stop = support.stop_event("The review found one bug.", prompt_id=support.OTHER_PROMPT_ID, background_tasks=[])

        # When
        result = self.run_script_on("review_heading.py", stop)

        # Then exit 0, a visible warning and no block decision
        self.assert_failed_open(result)

    def test_given_every_guide_was_recorded_when_javap_is_run_then_shell_guard_still_denies_it(self):
        # Given
        self.record_all(guide_reads(*EVERY_GUIDE))
        command = support.pre_bash("javap -c Foo")

        # When
        result = self.run_script_on("shell_guard.py", command)

        # Then
        self.assert_denied_by(result, "sources jar")


if __name__ == "__main__":
    unittest.main()

"""Tests for the harness gate ledger, its fold into state, the adapter logic in `handle` and the script's main()."""
import copy
import json
import os
import subprocess
import sys
import threading
import unittest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
if TESTS_DIR not in sys.path:
    sys.path.insert(0, TESTS_DIR)

import harness_gate_support as support  # noqa: E402

JAVA_FILE = "/work/project/src/Service.java"
NOTES_FILE = "/work/project/docs/notes.md"
CODE_GUIDES = ("CODE_STYLE.md", "CLEAN_ARCHITECTURE.md")
HEADING = "## Clean code and architecture"

REVIEW_SKILLS = ("code-review", "security-review", "engineering:code-review", "off-platform-core:code-review")
PARALLEL_READS = 40
UNUSABLE_STDIN = ("{not json", "", "[1, 2]")


def handle_when_ready(barrier, handle, event, errors):
    """Wait for every worker, then handle the event, so the appends really overlap."""
    try:
        barrier.wait(timeout=30)
        handle(event)
    except Exception as error:  # the test thread asserts that no worker failed
        errors.append(repr(error))


def run_all(workers):
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(timeout=60)


class LedgerEntriesTest(support.GateTestCase):
    def entries_of(self, event):
        return support.load_gate().ledger_entries(event)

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
        event = support.slash_command("engineering-writing:architectural-reduction-review")

        # When
        entries = self.entries_of(event)

        # Then
        self.assertEqual([{"kind": "skill", "name": "engineering-writing:architectural-reduction-review"}], entries)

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
        gate = support.load_gate()
        first_ledger = gate.ledger_entries(self.docs_reads("CODE_STYLE.md")[0])
        second_ledger = gate.ledger_entries(self.docs_reads("CLEAN_ARCHITECTURE.md")[0])
        event = support.pre_edit(JAVA_FILE, actor=support.FORK)

        # When
        state = gate.state_from_entries(first_ledger + second_ledger)
        decision = gate.decide_pre_tool_use(event, state, self.docs_root, support.staged_lookup_of())

        # Then
        self.assertIsNone(decision)

    def test_given_no_entries_when_state_is_built_then_nothing_counts_as_read(self):
        # Given
        gate = support.load_gate()
        event = support.pre_edit(JAVA_FILE, actor=support.SUBAGENT)

        # When
        state = gate.state_from_entries([])
        decision = gate.decide_pre_tool_use(event, state, self.docs_root, support.staged_lookup_of())

        # Then
        self.assert_denied_naming(decision, *self.docs_paths(*CODE_GUIDES))


class HandleLedgerTest(support.GateTestCase):
    def record(self, *events):
        for event in events:
            self.handle(event)

    def assert_pre_tool_use_output(self, output, kind):
        self.assertEqual({"hookSpecificOutput"}, set(output))
        decision = output["hookSpecificOutput"]
        self.assertEqual({"hookEventName", "permissionDecision", "permissionDecisionReason"}, set(decision))
        self.assertEqual("PreToolUse", decision["hookEventName"])
        self.assertEqual(kind, decision["permissionDecision"])
        self.assertTrue(decision["permissionDecisionReason"])

    def test_given_a_main_thread_read_when_handled_then_nothing_is_returned_and_the_main_ledger_gets_the_entry(self):
        # Given
        event = support.post_read(NOTES_FILE)

        # When
        output = self.handle(event)

        # Then
        self.assertIsNone(output)
        self.assertEqual([{"kind": "read", "path": NOTES_FILE}], self.ledger_entries_on_disk("main"))

    def test_given_a_subagent_read_when_handled_then_the_entry_goes_to_the_agent_ledger_only(self):
        # Given
        event = support.post_read(NOTES_FILE, actor=support.SUBAGENT)

        # When
        self.handle(event)

        # Then
        self.assertEqual([{"kind": "read", "path": NOTES_FILE}], self.ledger_entries_on_disk("agent-1"))
        self.assertFalse(os.path.exists(self.ledger_file("main")))

    def test_given_a_read_with_an_empty_agent_id_when_handled_then_the_entry_goes_to_the_main_ledger(self):
        # Given
        event = support.post_read(NOTES_FILE, actor=support.EMPTY_AGENT_ID)

        # When
        self.handle(event)

        # Then
        self.assertEqual([{"kind": "read", "path": NOTES_FILE}], self.ledger_entries_on_disk("main"))

    def test_given_two_reads_when_handled_then_each_entry_is_its_own_line_in_order(self):
        # Given
        events = [support.post_read("/work/project/a.md"), support.post_read("/work/project/b.md")]

        # When
        self.record(*events)

        # Then
        self.assertEqual(
            [{"kind": "read", "path": "/work/project/a.md"}, {"kind": "read", "path": "/work/project/b.md"}],
            self.ledger_entries_on_disk("main"),
        )

    def test_given_a_review_skill_call_when_handled_then_skill_and_review_entries_are_appended(self):
        # Given
        event = support.post_skill("engineering:code-review")

        # When
        self.handle(event)

        # Then
        entries = self.ledger_entries_on_disk("main")
        self.assertEqual(2, len(entries))
        self.assertIn({"kind": "skill", "name": "engineering:code-review"}, entries)
        self.assertIn({"kind": "review", "prompt_id": support.PROMPT_ID}, entries)

    def test_given_a_report_findings_call_when_handled_then_an_unreview_entry_is_appended(self):
        # Given
        event = support.post_report_findings()

        # When
        self.handle(event)

        # Then
        self.assertEqual([{"kind": "unreview", "prompt_id": support.PROMPT_ID}], self.ledger_entries_on_disk("main"))

    def test_given_no_ledger_yet_when_a_main_thread_edits_code_then_the_edit_is_denied_with_the_hook_output(self):
        # Given
        event = support.pre_edit(JAVA_FILE)

        # When
        output = self.handle(event)

        # Then
        self.assert_pre_tool_use_output(output, "deny")
        reason = output["hookSpecificOutput"]["permissionDecisionReason"]
        for path in self.docs_paths(*CODE_GUIDES):
            self.assertIn(path, reason)

    def test_given_both_guides_were_read_when_a_main_thread_edits_code_then_the_edit_asks(self):
        # Given
        self.record(*self.docs_reads(*CODE_GUIDES))
        event = support.pre_edit(JAVA_FILE)

        # When
        output = self.handle(event)

        # Then
        self.assert_pre_tool_use_output(output, "ask")

    def test_given_the_main_thread_read_the_guides_when_a_subagent_edits_then_it_does_not_inherit_them(self):
        # Given
        self.record(*self.docs_reads(*CODE_GUIDES))
        event = support.pre_edit(JAVA_FILE, actor=support.SUBAGENT)

        # When
        output = self.handle(event)

        # Then
        self.assert_pre_tool_use_output(output, "deny")

    def test_given_a_subagent_read_the_guides_when_it_edits_then_the_edit_is_allowed(self):
        # Given
        self.record(*self.docs_reads(*CODE_GUIDES, actor=support.SUBAGENT))
        event = support.pre_edit(JAVA_FILE, actor=support.SUBAGENT)

        # When
        output = self.handle(event)

        # Then
        self.assertIsNone(output)

    def test_given_one_subagent_read_the_guides_when_another_subagent_edits_then_it_is_denied(self):
        # Given
        self.record(*self.docs_reads(*CODE_GUIDES, actor=support.SUBAGENT))
        event = support.pre_edit(JAVA_FILE, actor=support.OTHER_SUBAGENT)

        # When
        output = self.handle(event)

        # Then
        self.assert_pre_tool_use_output(output, "deny")

    def test_given_the_main_thread_read_the_guides_when_a_fork_edits_then_it_inherits_them(self):
        # Given
        self.record(*self.docs_reads(*CODE_GUIDES))
        event = support.pre_edit(JAVA_FILE, actor=support.FORK)

        # When
        output = self.handle(event)

        # Then
        self.assertIsNone(output)

    def test_given_guides_read_by_the_main_thread_and_the_fork_when_the_fork_edits_then_both_count(self):
        # Given
        self.record(*self.docs_reads("CODE_STYLE.md"))
        self.record(*self.docs_reads("CLEAN_ARCHITECTURE.md", actor=support.FORK))
        event = support.pre_edit(JAVA_FILE, actor=support.FORK)

        # When
        output = self.handle(event)

        # Then
        self.assertIsNone(output)

    def test_given_a_fork_read_the_guides_when_the_main_thread_edits_then_the_fork_reads_do_not_count(self):
        # Given
        self.record(*self.docs_reads(*CODE_GUIDES, actor=support.FORK))
        event = support.pre_edit(JAVA_FILE)

        # When
        output = self.handle(event)

        # Then
        self.assert_pre_tool_use_output(output, "deny")

    def test_given_guides_read_in_another_session_when_a_subagent_edits_then_it_is_denied(self):
        # Given
        other_session_reads = [
            support.post_read(path, actor=support.SUBAGENT, session_id=support.OTHER_SESSION_ID)
            for path in self.docs_paths(*CODE_GUIDES)
        ]
        self.record(*other_session_reads)
        event = support.pre_edit(JAVA_FILE, actor=support.SUBAGENT)

        # When
        output = self.handle(event)

        # Then
        self.assert_pre_tool_use_output(output, "deny")

    def test_given_a_new_script_is_staged_when_the_main_thread_commits_then_the_staged_lookup_drives_an_ask(self):
        # Given
        event = support.pre_bash('git commit -m "msg"')

        # When
        output = self.handle(event, staged=[("A", "src/app.py")])

        # Then
        self.assert_pre_tool_use_output(output, "ask")

    def test_given_a_typed_review_command_with_no_guides_read_when_handled_then_it_is_recorded_and_not_denied(self):
        # Given
        event = support.slash_command("engineering:code-review")

        # When
        output = self.handle(event)

        # Then
        self.assertIsNone(output)
        entries = self.ledger_entries_on_disk("main")
        self.assertIn({"kind": "skill", "name": "engineering:code-review"}, entries)
        self.assertIn({"kind": "review", "prompt_id": support.PROMPT_ID}, entries)

    def test_given_a_typed_reduction_command_when_the_main_thread_exits_plan_mode_then_it_is_allowed(self):
        # Given
        self.record(support.slash_command("engineering-writing:architectural-reduction-review"))
        event = support.pre_exit_plan_mode()

        # When
        output = self.handle(event)

        # Then
        self.assertIsNone(output)

    def test_given_no_reduction_review_when_the_main_thread_exits_plan_mode_then_it_is_denied(self):
        # Given
        event = support.pre_exit_plan_mode()

        # When
        output = self.handle(event)

        # Then
        self.assert_pre_tool_use_output(output, "deny")

    def test_given_a_review_without_the_heading_when_the_main_thread_stops_then_the_hook_output_blocks(self):
        # Given
        self.record(support.post_skill("engineering:code-review"))
        event = support.stop_event("Findings: none.")

        # When
        output = self.handle(event)

        # Then
        self.assertEqual({"decision", "reason"}, set(output))
        self.assertEqual("block", output["decision"])
        self.assertIn(HEADING, output["reason"])

    def test_given_a_review_with_the_heading_when_the_main_thread_stops_then_it_is_not_blocked(self):
        # Given
        self.record(support.post_skill("engineering:code-review"))
        event = support.stop_event("Findings: none.\n\n" + HEADING + "\n- Nothing to flag.")

        # When
        output = self.handle(event)

        # Then
        self.assertIsNone(output)

    def test_given_a_review_in_an_earlier_turn_when_a_later_turn_stops_then_it_is_not_blocked(self):
        # Given
        self.record(support.post_skill("engineering:code-review", prompt_id=support.PROMPT_ID))
        event = support.stop_event("Done.", prompt_id=support.OTHER_PROMPT_ID)

        # When
        output = self.handle(event)

        # Then
        self.assertIsNone(output)

    def test_given_the_stop_hook_is_already_active_when_a_review_reply_lacks_the_heading_then_it_is_not_blocked(self):
        # Given
        self.record(support.post_skill("engineering:code-review"))
        event = support.stop_event("Findings: none.", stop_hook_active=True)

        # When
        output = self.handle(event)

        # Then
        self.assertIsNone(output)

    def test_given_findings_reported_through_the_tool_after_a_review_when_stopping_then_it_is_not_blocked(self):
        # Given
        self.record(support.post_skill("engineering:code-review"), support.post_report_findings())
        event = support.stop_event("Reported through the findings tool.")

        # When
        output = self.handle(event)

        # Then
        self.assertIsNone(output)

    def test_given_a_typed_review_command_without_the_heading_when_the_main_thread_stops_then_it_is_blocked(self):
        # Given
        self.record(support.slash_command("code-review"))
        event = support.stop_event("Findings: none.")

        # When
        output = self.handle(event)

        # Then
        self.assertEqual("block", output["decision"])

    def test_given_the_exempt_standards_review_without_the_heading_when_stopping_then_it_is_not_blocked(self):
        # Given
        self.record(support.post_skill("mattpocock-skills:code-review"))
        event = support.stop_event("Standards and spec findings.")

        # When
        output = self.handle(event)

        # Then
        self.assertIsNone(output)

    def test_given_a_review_run_by_a_subagent_when_the_main_thread_stops_then_only_main_entries_count(self):
        # Given
        self.record(support.post_skill("engineering:code-review", actor=support.SUBAGENT))
        event = support.stop_event("Done.")

        # When
        output = self.handle(event)

        # Then
        self.assertIsNone(output)

    def test_given_no_ledger_for_the_session_when_the_main_thread_stops_then_it_is_not_blocked(self):
        # Given
        event = support.stop_event("Done.")

        # When
        output = self.handle(event)

        # Then
        self.assertIsNone(output)

    def test_given_the_implementation_procedure_was_read_when_a_coding_agent_is_dispatched_then_it_is_allowed(self):
        # Given
        self.record(*self.docs_reads("references/implementation.md"))
        event = support.pre_agent("general-purpose")

        # When
        output = self.handle(event)

        # Then
        self.assertIsNone(output)

    def test_given_no_review_guides_read_when_a_review_skill_is_called_then_it_is_denied(self):
        # Given
        event = support.pre_skill("engineering:code-review")

        # When
        output = self.handle(event)

        # Then
        self.assert_pre_tool_use_output(output, "deny")


class ParallelAppendTest(support.GateTestCase):
    def test_given_many_parallel_reads_when_handled_together_then_every_entry_lands_as_a_whole_line(self):
        # Given: import before starting threads, so a missing module fails here and not inside a worker
        support.load_gate()
        paths = ["/work/project/file_%d.md" % number for number in range(PARALLEL_READS)]
        barrier = threading.Barrier(PARALLEL_READS)
        errors = []
        workers = [
            threading.Thread(target=handle_when_ready, args=(barrier, self.handle, support.post_read(path), errors))
            for path in paths
        ]

        # When
        run_all(workers)

        # Then
        self.assertEqual([], errors)
        entries = self.ledger_entries_on_disk("main")
        self.assertEqual(sorted(paths), sorted(entry["path"] for entry in entries))


class AdapterProcessTest(support.GateTestCase):
    def run_script(self, stdin_text):
        return subprocess.run(
            [sys.executable, "-I", support.SCRIPT_PATH],
            input=stdin_text,
            capture_output=True,
            text=True,
            timeout=30,
            env=dict(os.environ, TMPDIR=self.workdir),
        )

    def test_given_unusable_stdin_when_the_script_runs_then_it_exits_zero_with_a_system_message_and_allows(self):
        # Given each kind of unusable stdin
        for stdin_text in UNUSABLE_STDIN:
            with self.subTest(stdin_text=stdin_text):
                # When
                result = self.run_script(stdin_text)

                # Then
                self.assertEqual(0, result.returncode, result.stderr)
                output = json.loads(result.stdout)
                self.assertTrue(output["systemMessage"])
                self.assertNotIn("hookSpecificOutput", output)
                self.assertNotIn("decision", output)

    def test_given_a_main_thread_code_edit_on_stdin_when_the_script_runs_then_it_prints_a_deny_decision(self):
        # Given
        stdin_text = json.dumps(support.pre_edit(JAVA_FILE))

        # When
        result = self.run_script(stdin_text)

        # Then
        self.assertEqual(0, result.returncode, result.stderr)
        decision = json.loads(result.stdout)["hookSpecificOutput"]
        self.assertEqual("PreToolUse", decision["hookEventName"])
        self.assertEqual("deny", decision["permissionDecision"])


if __name__ == "__main__":
    unittest.main()

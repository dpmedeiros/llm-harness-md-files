"""Tests for `read_gate.decide_read_gate` on agent dispatch, review skill and plan exit calls."""
import os
import sys
import unittest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
if TESTS_DIR not in sys.path:
    sys.path.insert(0, TESTS_DIR)

import gate_test_support as support  # noqa: E402

CODE_GUIDES = ("CODE_STYLE.md", "CLEAN_ARCHITECTURE.md")
REVIEW_GUIDES = ("CLEAN_CODE.md", "CLEAN_ARCHITECTURE.md")
IMPLEMENTATION_PROCEDURE = "references/implementation.md"

CODING_CAPABLE_TYPES = (None, "general-purpose", "claude", "fork", "custom-implementer")
READ_ONLY_TYPES = ("Explore", "Plan", "claude-code-guide", "statusline-setup", "web-fetch")

REVIEW_SKILLS = (
    "code-review",
    "security-review",
    "engineering:code-review",
    "off-platform-core:code-review",
    "mattpocock-skills:code-review",
    "plugin:security-review",
)
NON_REVIEW_SKILLS = (
    "engineering:architecture",
    "tdd",
    "mattpocock-skills:tdd",
    "code-review-helper",
    "engineering:code-reviewer",
    "review",
    "team:code-review:extra",
)


class AgentDispatchGateTest(support.GateTestCase):
    def test_given_coding_capable_agent_types_when_dispatched_unread_then_deny_names_the_procedure(self):
        # Given each coding-capable type, including a missing one
        for subagent_type in CODING_CAPABLE_TYPES:
            with self.subTest(subagent_type=subagent_type):
                event = support.pre_agent(subagent_type)

                # When
                decision = self.decide_read(event)

                # Then
                self.assert_denied_naming(decision, self.docs_path(IMPLEMENTATION_PROCEDURE))

    def test_given_read_only_agent_types_when_dispatched_unread_then_there_is_no_opinion(self):
        # Given each read-only type
        for subagent_type in READ_ONLY_TYPES:
            with self.subTest(subagent_type=subagent_type):
                event = support.pre_agent(subagent_type)

                # When
                decision = self.decide_read(event)

                # Then
                self.assertIsNone(decision)

    def test_given_the_procedure_was_read_when_a_coding_agent_is_dispatched_then_it_is_allowed(self):
        # Given
        reads = self.docs_reads(IMPLEMENTATION_PROCEDURE)
        event = support.pre_agent("general-purpose")

        # When
        decision = self.decide_read(event, after=reads)

        # Then
        self.assertIsNone(decision)

    def test_given_a_different_guide_was_read_when_a_coding_agent_is_dispatched_then_it_is_denied(self):
        # Given
        reads = self.docs_reads(*CODE_GUIDES)
        event = support.pre_agent("general-purpose")

        # When
        decision = self.decide_read(event, after=reads)

        # Then
        self.assert_denied_naming(decision, self.docs_path(IMPLEMENTATION_PROCEDURE))

    def test_given_a_subagent_when_it_dispatches_a_coding_agent_unread_then_it_is_denied(self):
        # Given
        event = support.pre_agent("general-purpose", actor=support.SUBAGENT)

        # When
        decision = self.decide_read(event)

        # Then
        self.assert_denied_naming(decision, self.docs_path(IMPLEMENTATION_PROCEDURE))


class ReviewSkillGateTest(support.GateTestCase):
    def test_given_review_skills_when_called_with_no_guide_read_then_deny_names_both_review_guides(self):
        # Given each review skill name
        for skill in REVIEW_SKILLS:
            with self.subTest(skill=skill):
                event = support.pre_skill(skill)

                # When
                decision = self.decide_read(event)

                # Then
                self.assert_denied_naming(decision, *self.docs_paths(*REVIEW_GUIDES))

    def test_given_review_skills_when_both_review_guides_were_read_then_they_are_allowed(self):
        # Given
        reads = self.docs_reads(*REVIEW_GUIDES)

        for skill in REVIEW_SKILLS:
            with self.subTest(skill=skill):
                event = support.pre_skill(skill)

                # When
                decision = self.decide_read(event, after=reads)

                # Then
                self.assertIsNone(decision)

    def test_given_only_clean_architecture_was_read_when_a_review_skill_is_called_then_deny_names_clean_code(self):
        # Given
        reads = self.docs_reads("CLEAN_ARCHITECTURE.md")
        event = support.pre_skill("engineering:code-review")

        # When
        decision = self.decide_read(event, after=reads)

        # Then
        self.assert_denied_naming(decision, self.docs_path("CLEAN_CODE.md"))
        self.assert_reason_omits(decision, self.docs_path("CLEAN_ARCHITECTURE.md"))

    def test_given_skills_whose_last_segment_is_not_a_review_name_when_called_unread_then_no_opinion(self):
        # Given each non-review skill name
        for skill in NON_REVIEW_SKILLS:
            with self.subTest(skill=skill):
                event = support.pre_skill(skill)

                # When
                decision = self.decide_read(event)

                # Then
                self.assertIsNone(decision)

    def test_given_the_exempt_review_skill_when_called_unread_then_it_is_still_denied_before_the_stop_rule(self):
        # Given: the mattpocock-skills exemption applies to the stop rule only
        event = support.pre_skill("mattpocock-skills:code-review")

        # When
        decision = self.decide_read(event)

        # Then
        self.assert_denied_naming(decision, *self.docs_paths(*REVIEW_GUIDES))


class ExitPlanModeGateTest(support.GateTestCase):
    def test_given_no_reduction_review_when_exiting_plan_mode_then_it_is_denied(self):
        # Given
        event = support.pre_exit_plan_mode()

        # When
        decision = self.decide_read(event)

        # Then
        self.assert_decision(decision, "deny")

    def test_given_the_reduction_skill_was_called_when_exiting_plan_mode_then_it_is_allowed(self):
        # Given each way the skill name can appear
        for skill in ("architectural-reduction-review", "engineering-writing:architectural-reduction-review"):
            with self.subTest(skill=skill):
                skill_call = support.post_skill(skill)
                event = support.pre_exit_plan_mode()

                # When
                decision = self.decide_read(event, after=[skill_call])

                # Then
                self.assertIsNone(decision)

    def test_given_the_reduction_skill_was_typed_as_a_slash_command_when_exiting_plan_mode_then_it_is_allowed(self):
        # Given
        typed_command = support.slash_command("engineering-writing:architectural-reduction-review")
        event = support.pre_exit_plan_mode()

        # When
        decision = self.decide_read(event, after=[typed_command])

        # Then
        self.assertIsNone(decision)

    def test_given_the_reduction_skill_file_was_read_when_exiting_plan_mode_then_it_is_allowed(self):
        # Given
        read = support.post_read("/home/user/.claude/skills/architectural-reduction-review/SKILL.md")
        event = support.pre_exit_plan_mode()

        # When
        decision = self.decide_read(event, after=[read])

        # Then
        self.assertIsNone(decision)

    def test_given_other_skills_and_files_were_used_when_exiting_plan_mode_then_it_is_denied(self):
        # Given
        usage = [
            support.post_skill("engineering:architecture"),
            support.post_read("/home/user/.claude/skills/architectural-reduction-review/README.md"),
            support.post_read("/home/user/.claude/skills/other-review/SKILL.md"),
        ]
        event = support.pre_exit_plan_mode()

        # When
        decision = self.decide_read(event, after=usage)

        # Then
        self.assert_decision(decision, "deny")


class UnrelatedToolTest(support.GateTestCase):
    def test_given_an_unrelated_tool_when_nothing_was_read_then_there_is_no_opinion(self):
        # Given
        event = support.pre_other_tool("Grep")

        # When
        decision = self.decide_read(event)

        # Then
        self.assertIsNone(decision)


if __name__ == "__main__":
    unittest.main()

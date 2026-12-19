"""Exercise the Claude routes shipped by the Harness Gate package."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
if TESTS_DIR not in sys.path:
    sys.path.insert(0, TESTS_DIR)

import gate_test_support as support  # noqa: E402
from hooks_registration_test import load_config, registrations_of  # noqa: E402


class PackageOwnershipTest(support.ScriptTestCase):
    def test_harness_package_contains_only_its_own_skills_and_guides(self):
        root = Path(support.REPO_ROOT)
        for skill in ("check-instruction-and-plugin-changes", "inspect-java-dependencies"):
            self.assertTrue((root / "skills" / skill / "SKILL.md").is_file())
        obsolete_paths = (
            "AGENTS.md",
            "install.sh",
            "hooks/review_command.py",
            "skills/code-review",
            "skills/review-sources",
            "skills/jira",
            "dpmedeiros-llm-harness/CODE_STYLE.md",
            "dpmedeiros-llm-harness/CLEAN_CODE.md",
            "dpmedeiros-llm-harness/CLEAN_ARCHITECTURE.md",
            "dpmedeiros-llm-harness/references/implementation.md",
        )
        for item in obsolete_paths:
            with self.subTest(path=item):
                path = root / item
                self.assertFalse(path.exists() or path.is_symlink())

    def decisions(self, event):
        env = dict(self.script_env(), CLAUDE_PLUGIN_ROOT=support.REPO_ROOT, PYTHONSAFEPATH="1", PYTHONDONTWRITEBYTECODE="1")
        env.pop("PYTHONPATH", None)
        outputs = []
        for route in registrations_of(load_config()):
            if route.event != event["hook_event_name"]:
                continue
            if route.matcher and event.get("tool_name") not in route.matcher.split("|"):
                continue
            result = subprocess.run(
                ["sh", "-c", route.command],
                input=json.dumps(event),
                capture_output=True,
                text=True,
                cwd=self.workdir,
                env=env,
                timeout=route.timeout,
                check=True,
            )
            if result.stdout.strip():
                outputs.append(json.loads(result.stdout))
        return outputs

    def test_instruction_edit_requires_authoring_guide_and_then_proceeds(self):
        guide = Path(support.REPO_ROOT, support.DOCS_DIR_NAME, "SKILL_AUTHORING.md")
        self.assertTrue(guide.is_file(), guide)
        # This edit belongs to both policies when both packages are installed.
        edit = support.pre_edit("/work/project/skills/sample/tools/run.rb")
        [output] = self.decisions(edit)
        self.assert_pre_tool_use_output(output, "deny")
        reason = output["hookSpecificOutput"]["permissionDecisionReason"]
        self.assertIn(str(guide), reason)
        self.assertNotIn("CODE_STYLE.md", reason)

        self.assertEqual([], self.decisions(support.post_read(str(guide))))
        self.assertEqual([], self.decisions(edit))

    def test_registered_javap_guard_still_denies_with_source_jar_guidance(self):
        [output] = self.decisions(support.pre_bash("javap -c Foo"))
        self.assert_pre_tool_use_output(output, "deny")
        self.assertIn("sources jar", output["hookSpecificOutput"]["permissionDecisionReason"])

    def test_implementation_and_review_events_have_no_harness_gate_decision(self):
        events = (
            support.pre_edit("/work/project/src/service.rb"),
            support.pre_agent("general-purpose"),
            support.pre_skill("code-review"),
            support.expansion_event("code-review"),
        )
        for event in events:
            with self.subTest(event=event):
                self.assertEqual([], self.decisions(event))

    def test_commit_with_untested_new_script_has_no_harness_gate_decision(self):
        env = self.script_env()
        subprocess.run(["git", "init", "-q"], cwd=self.workdir, env=env, check=True)
        Path(self.workdir, "deploy.sh").write_text("#!/bin/sh\n", encoding="utf-8")
        subprocess.run(["git", "add", "deploy.sh"], cwd=self.workdir, env=env, check=True)
        event = support.pre_bash("git commit -m sample")
        event["cwd"] = self.workdir
        self.assertEqual([], self.decisions(event))

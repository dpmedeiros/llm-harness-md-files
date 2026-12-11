"""Tests for `installed_skills`: whether the engineering-writing skill is installed under a Claude config directory.

The skill counts as installed when `plugins/installed_plugins.json` has a key under its top-level `plugins` object
whose part before `@` is exactly `engineering-writing`, or when `skills/engineering-writing/SKILL.md` exists. A
missing, unreadable or malformed plugins file counts as not installed, unless the standalone skill file exists.
"""
import json
import os
import sys
import unittest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
if TESTS_DIR not in sys.path:
    sys.path.insert(0, TESTS_DIR)

import gate_test_support as support  # noqa: E402

ENGINEERING_WRITING = support.ENGINEERING_WRITING


def plugin_keys_that_install_engineering_writing():
    return {
        "from the shared marketplace": support.ENGINEERING_WRITING_PLUGIN_KEY,
        "from another marketplace": "engineering-writing@local-marketplace",
    }


def plugin_keys_that_do_not_install_engineering_writing():
    return {
        "another plugin": support.OTHER_PLUGIN_KEY,
        "a name that ends before the skill's": "agent-engineering@agent-plugin-marketplace",
        "a name that extends the skill's": "engineering-writing-extra@agent-plugin-marketplace",
        "a name that contains the skill's": "agent-engineering-writing@agent-plugin-marketplace",
        "the skill's name as the marketplace": "harness-gate@engineering-writing",
        "a different case": "Engineering-Writing@agent-plugin-marketplace",
    }


def malformed_installed_plugins_texts():
    return {
        "an empty file": "",
        "text that is not JSON": "not json {",
        "a JSON array": json.dumps([support.ENGINEERING_WRITING_PLUGIN_KEY]),
        "a JSON string": json.dumps(support.ENGINEERING_WRITING_PLUGIN_KEY),
        "no plugins object": json.dumps({"version": 2}),
        "plugins as a list": json.dumps({"version": 2, "plugins": [support.ENGINEERING_WRITING_PLUGIN_KEY]}),
        "plugins as null": json.dumps({"version": 2, "plugins": None}),
        "the key outside the plugins object": json.dumps(
            {"version": 2, "plugins": {}, support.ENGINEERING_WRITING_PLUGIN_KEY: []}
        ),
    }


class EngineeringWritingInstalledTest(support.GateTestCase):
    def installed(self, config_dir):
        return support.load_module("installed_skills").engineering_writing_installed(config_dir)

    def test_given_the_plugin_in_installed_plugins_when_checked_then_it_is_installed(self):
        # Given each key that installs the engineering-writing plugin, beside another plugin
        for index, (name, key) in enumerate(plugin_keys_that_install_engineering_writing().items()):
            with self.subTest(plugin=name):
                config_dir = self.new_config_dir("config-" + str(index))
                support.write_installed_plugins(config_dir, support.OTHER_PLUGIN_KEY, key)

                # When
                installed = self.installed(config_dir)

                # Then
                self.assertTrue(installed)

    def test_given_only_other_plugins_in_installed_plugins_when_checked_then_it_is_not_installed(self):
        # Given each key whose part before `@` is not exactly the skill's name
        for index, (name, key) in enumerate(plugin_keys_that_do_not_install_engineering_writing().items()):
            with self.subTest(plugin=name):
                config_dir = self.new_config_dir("config-" + str(index))
                support.write_installed_plugins(config_dir, key)

                # When
                installed = self.installed(config_dir)

                # Then
                self.assertFalse(installed)

    def test_given_an_empty_plugins_object_when_checked_then_it_is_not_installed(self):
        # Given
        config_dir = self.new_config_dir("config")
        support.write_installed_plugins(config_dir)

        # When
        installed = self.installed(config_dir)

        # Then
        self.assertFalse(installed)

    def test_given_no_installed_plugins_file_when_checked_then_it_is_not_installed(self):
        # Given
        config_dir = self.new_config_dir("config")

        # When
        installed = self.installed(config_dir)

        # Then
        self.assertFalse(installed)

    def test_given_a_config_dir_that_does_not_exist_when_checked_then_it_is_not_installed(self):
        # Given
        config_dir = os.path.join(self.workdir, "missing-config")

        # When
        installed = self.installed(config_dir)

        # Then
        self.assertFalse(installed)

    def test_given_a_malformed_installed_plugins_file_when_checked_then_it_is_not_installed(self):
        # Given each malformed plugins file
        for index, (name, text) in enumerate(malformed_installed_plugins_texts().items()):
            with self.subTest(installed_plugins=name):
                config_dir = self.new_config_dir("config-" + str(index))
                support.write_installed_plugins_text(config_dir, text)

                # When
                installed = self.installed(config_dir)

                # Then
                self.assertFalse(installed)

    def test_given_an_unreadable_installed_plugins_file_when_checked_then_it_is_not_installed(self):
        # Given a plugins file that lists the plugin but cannot be read
        config_dir = self.new_config_dir("config")
        path = support.write_installed_plugins(config_dir, support.ENGINEERING_WRITING_PLUGIN_KEY)
        os.chmod(path, 0o000)
        self.addCleanup(os.chmod, path, 0o600)
        if os.access(path, os.R_OK):
            self.skipTest("file permissions do not stop this user from reading")

        # When
        installed = self.installed(config_dir)

        # Then
        self.assertFalse(installed)

    def test_given_installed_plugins_as_a_directory_when_checked_then_it_is_not_installed(self):
        # Given
        config_dir = self.new_config_dir("config")
        os.makedirs(support.installed_plugins_path(config_dir))

        # When
        installed = self.installed(config_dir)

        # Then
        self.assertFalse(installed)

    def test_given_the_standalone_skill_file_when_checked_then_it_is_installed(self):
        # Given
        config_dir = self.new_config_dir("config")
        support.write_standalone_skill(config_dir, ENGINEERING_WRITING)

        # When
        installed = self.installed(config_dir)

        # Then
        self.assertTrue(installed)

    def test_given_the_standalone_skill_and_a_malformed_plugins_file_when_checked_then_it_is_installed(self):
        # Given
        config_dir = self.new_config_dir("config")
        support.write_installed_plugins_text(config_dir, "not json {")
        support.write_standalone_skill(config_dir, ENGINEERING_WRITING)

        # When
        installed = self.installed(config_dir)

        # Then
        self.assertTrue(installed)

    def test_given_a_standalone_skill_directory_without_skill_md_when_checked_then_it_is_not_installed(self):
        # Given
        config_dir = self.new_config_dir("config")
        os.makedirs(os.path.join(config_dir, "skills", ENGINEERING_WRITING))

        # When
        installed = self.installed(config_dir)

        # Then
        self.assertFalse(installed)

    def test_given_only_another_standalone_skill_when_checked_then_it_is_not_installed(self):
        # Given
        config_dir = self.new_config_dir("config")
        support.write_standalone_skill(config_dir, "engineering-writing-extra")

        # When
        installed = self.installed(config_dir)

        # Then
        self.assertFalse(installed)


if __name__ == "__main__":
    unittest.main()

"""Tests for `gate_rules`: the shared tables and the pure predicates over paths and skill names.

`has_path_suffix` takes two arguments, so its behavior is pinned through `decide_read_gate` in
`read_gate_edit_test.py` and `read_gate_calls_test.py`. The skill-file and guide helpers live in `read_gate`.
"""
import contextlib
import importlib
import inspect
import os
import sys
import unittest
from unittest import mock

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
if TESTS_DIR not in sys.path:
    sys.path.insert(0, TESTS_DIR)

import gate_test_support as support  # noqa: E402

CODE_EXTENSIONS = (
    ".java", ".kt", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".py", ".sh", ".go",
    ".rs", ".rb", ".c", ".cc", ".cpp", ".h", ".hpp", ".cs", ".swift", ".scala", ".php",
)
UPPERCASE_CODE_FILES = ("Main.JAVA", "script.Py", "app.TS")
NON_CODE_FILES = ("notes.md", "config.json", "ci.yml", "pyproject.toml", "readme.txt", "Makefile", "notes")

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

LAST_SEGMENTS = (
    ("code-review", "code-review"),
    ("engineering:code-review", "code-review"),
    ("team:code-review:extra", "extra"),
)

MOVED_TO_READ_GATE = (
    "is_skill_file",
    "guide_path",
    "language_guides",
    "LANGUAGE_STEMS",
    "LANGUAGE_GUIDE_DIR",
    "SKILL_FILE_NAME",
    "SKILLS_DIRECTORY",
)

FILE_SYSTEM_FUNCTIONS = ("builtins.open", "os.path.isfile", "os.path.exists", "os.listdir")
SAMPLE_ARGUMENT = "/work/project/src/tool.py"
PURE_PREDICATES = ("is_code_file", "is_review_skill", "last_segment", "has_path_suffix")


class FileSystemAccessed(Exception):
    """Raised by the patched file-system functions."""


class GateRulesTestCase(unittest.TestCase):
    def rules(self):
        return support.load_module("gate_rules")


class IsCodeFileTest(GateRulesTestCase):
    def test_given_each_allowlisted_extension_when_checked_then_the_file_is_code(self):
        for extension in CODE_EXTENSIONS:
            with self.subTest(extension=extension):
                # Given
                path = "/work/project/src/file" + extension

                # When
                result = self.rules().is_code_file(path)

                # Then
                self.assertTrue(result)

    def test_given_uppercase_extensions_when_checked_then_the_file_is_still_code(self):
        for file_name in UPPERCASE_CODE_FILES:
            with self.subTest(file_name=file_name):
                # Given
                path = "/work/project/src/" + file_name

                # When
                result = self.rules().is_code_file(path)

                # Then
                self.assertTrue(result)

    def test_given_docs_config_and_extensionless_files_when_checked_then_they_are_not_code(self):
        for file_name in NON_CODE_FILES:
            with self.subTest(file_name=file_name):
                # Given
                path = "/work/project/docs/" + file_name

                # When
                result = self.rules().is_code_file(path)

                # Then
                self.assertFalse(result)


class IsReviewSkillTest(GateRulesTestCase):
    def test_given_names_whose_last_segment_is_a_review_name_when_checked_then_they_are_review_skills(self):
        for name in REVIEW_SKILLS:
            with self.subTest(name=name):
                # Given the skill name

                # When
                result = self.rules().is_review_skill(name)

                # Then
                self.assertTrue(result)

    def test_given_names_whose_last_segment_is_not_a_review_name_when_checked_then_they_are_not_review_skills(self):
        for name in NON_REVIEW_SKILLS:
            with self.subTest(name=name):
                # Given the skill name

                # When
                result = self.rules().is_review_skill(name)

                # Then
                self.assertFalse(result)


class LastSegmentTest(GateRulesTestCase):
    def test_given_names_with_and_without_colons_when_split_then_the_last_segment_is_returned(self):
        for name, expected in LAST_SEGMENTS:
            with self.subTest(name=name):
                # Given the skill name

                # When
                segment = self.rules().last_segment(name)

                # Then
                self.assertEqual(expected, segment)


def public_functions(module):
    return [
        function
        for name, function in inspect.getmembers(module, inspect.isfunction)
        if not name.startswith("_") and function.__module__ == module.__name__
    ]


def accessed_file_system(function):
    """Call the function with the sample string for every parameter and report whether it reached the file system."""
    arguments = [SAMPLE_ARGUMENT] * len(inspect.signature(function).parameters)
    try:
        function(*arguments)
    except FileSystemAccessed:
        return True
    return False


class MovedNamesTest(GateRulesTestCase):
    def test_given_the_names_that_moved_to_read_gate_when_gate_rules_is_imported_then_it_defines_none_of_them(self):
        # Given
        rules = self.rules()

        # When
        still_defined = [name for name in MOVED_TO_READ_GATE if hasattr(rules, name)]

        # Then
        self.assertEqual([], still_defined, "gate_rules still defines names that moved to read_gate")


class NoFileIoTest(unittest.TestCase):
    def forget_imported_module(self, module_name):
        support.load_module(module_name)  # puts the hooks directory on sys.path
        self.addCleanup(sys.modules.__setitem__, module_name, sys.modules.pop(module_name))

    def import_and_call_with_the_file_system_refused(self, module_name):
        """Import the module afresh, call each public function, and map its name to whether it touched the files."""
        with contextlib.ExitStack() as patches:
            for target in FILE_SYSTEM_FUNCTIONS:
                patches.enter_context(mock.patch(target, side_effect=FileSystemAccessed(target)))
            module = importlib.import_module(module_name)
            return {function.__name__: accessed_file_system(function) for function in public_functions(module)}

    def test_given_file_system_calls_that_raise_when_gate_rules_is_imported_and_called_then_none_raised(self):
        # Given
        self.forget_imported_module("gate_rules")

        # When
        accessed = self.import_and_call_with_the_file_system_refused("gate_rules")

        # Then
        self.assertEqual([], sorted(name for name, touched in accessed.items() if touched))
        self.assertLessEqual(set(PURE_PREDICATES), set(accessed))


if __name__ == "__main__":
    unittest.main()

"""Tests of check_coverage.sh and missed_lines.escript with a real rebar3, whose
words they read: python3 -B -m unittest test_check_coverage.py"""

import os
import subprocess
import tempfile
import unittest

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "check_coverage.sh")
COMMAND = "rebar3 do eunit --cover, cover --min_coverage=100"
MODULE = """-module(demo).
-export([half/1]).
half(true) ->
    yes;
half(false) ->
    "100%|no".
"""
TESTS = """-module(demo_tests).
-include_lib("eunit/include/eunit.hrl").
half_test() ->
    {}.
"""
FILES = {
    "rebar.config": "{cover_enabled, true}.\n",
    "src/demo.app.src": '{application, demo, [{vsn, "1.0.0"}, {applications, [kernel, stdlib]}]}.\n',
    "src/demo.erl": MODULE,
}
FULL = "?assertEqual(yes, demo:half(true)), demo:half(false)"
HALF = "?assertEqual(yes, demo:half(true))"
WRONG = "?assertEqual(no, demo:half(true))"


class Test(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        for path in ("src", "test", "temp"):
            os.mkdir(os.path.join(self.folder, path))
        for path, text in FILES.items():
            self.write(path, text)
        subprocess.run(["git", "init", "-q"], cwd=self.folder, check=True)

    def write(self, path, text):
        with open(os.path.join(self.folder, path), "w", encoding="utf-8") as file:
            file.write(text)

    def run_action(self, test, command=COMMAND):
        """The exit status, what it printed, and the page of the run."""
        self.write("test/demo_tests.erl", TESTS.format(test))
        page = os.path.join(self.folder, "temp", "page.md")
        self.write("temp/page.md", "")
        env = os.environ | {
            "COMMAND": command,
            "RUNNER_TEMP": os.path.join(self.folder, "temp"),
            "GITHUB_ACTIONS": "true",
            "GITHUB_STEP_SUMMARY": page,
        }
        done = subprocess.run([SCRIPT], cwd=self.folder, env=env, capture_output=True, text=True, check=False)
        with open(page, encoding="utf-8") as file:
            return done.returncode, done.stdout + done.stderr, file.read()

    def test_a_missed_line_and_then_none(self):
        status, out, page = self.run_action(HALF)
        self.assertEqual(status, 1, out)
        self.assertIn("Coverage: 50.000%, 1 of 2 lines", out)
        self.assertIn('::error file=src/demo.erl,line=6,title=No test reaches this line::"100%25|no".', out)
        self.assertIn('| demo | 6 | `` "100%\\|no". `` |', page)

        # What the first run left in _build must not count in the second.
        self.write("_build/test/cover/old.coverdata", "not a coverage file")
        os.makedirs(os.path.join(self.folder, "_build/test/logs/old"))
        status, out, page = self.run_action(FULL)
        self.assertEqual(status, 0, out)
        self.assertEqual(page, "Coverage: 100.000%, 2 of 2 lines\n")
        self.assertNotIn("::", page + out.partition("Coverage:")[2])
        self.assertFalse(os.path.exists(os.path.join(self.folder, "_build/test/logs/old")))

    def test_a_failed_test_says_nothing_about_lines(self):
        status, out, page = self.run_action(WRONG)
        self.assertEqual((status, page), (1, ""), out)
        self.assertNotIn("Coverage:", out)

    def test_a_gate_below_all_lines(self):
        status, out, page = self.run_action(HALF, COMMAND.replace("100", "40"))
        self.assertEqual((status, page), (0, "Coverage: 50.000%, 1 of 2 lines\n"), out)
        self.assertNotIn("::error", out)

    def test_ends_as_the_command_did(self):
        self.assertEqual(self.run_action(FULL, "exit 7")[0], 7)
        self.assertEqual(self.run_action(FULL, "false | true")[0], 1)
        self.assertEqual(self.run_action(FULL, "false\ntrue")[0], 1)

    def test_a_report_that_fails_changes_nothing(self):
        for test, status in ((FULL, 0), (HALF, 1)):
            with self.subTest(status):
                broken = f"trap 'echo broken > _build/test/cover/broken.coverdata' EXIT; {COMMAND}"
                done, out, _ = self.run_action(test, broken)
                self.assertEqual(done, status, out)
                self.assertIn("::warning::The coverage could not be shown", out)

    def test_words_on_standard_error(self):
        out = self.run_action(FULL, "echo 'Requiring 100% coverage to pass' >&2; exit 1")[1]
        self.assertIn("No coverage data", out)

    def test_a_module_that_a_tool_made(self):
        self.write(".gitignore", "src/made.erl\n")
        self.write("src/made.erl", "-module(made).\n-export([f/0]).\nf() -> 1.\n")
        status, out, page = self.run_action(FULL)
        self.assertEqual(status, 1, out)
        self.assertIn("| made | 3 |", page)
        self.assertNotIn("::error file", out)

    def test_not_more_than_a_hundred_lines_on_the_page(self):
        clauses = ";\n".join(f"f({n}) -> {n}" for n in range(103))
        self.write("src/many.erl", f"-module(many).\n-export([f/1]).\n{clauses}.\n")
        page = self.run_action(FULL)[2]
        self.assertEqual(page.count("| many |"), 100)
        self.assertIn("\nand 3 more\n", page)


if __name__ == "__main__":
    unittest.main()

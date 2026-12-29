"""Tests of write_version.sh: python3 -B test_write_version.py"""

import os
import subprocess
import tempfile
import unittest

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "write_version.sh")
SEMVER = "{application, demo, [{vsn, semver}]}.\n"


class Test(unittest.TestCase):
    def run_in(self, files, ref="1.2.3", kind="tag"):
        """The exit status, and the files after it."""
        with tempfile.TemporaryDirectory() as folder:
            os.mkdir(os.path.join(folder, "src"))
            for path, text in files.items():
                with open(os.path.join(folder, path), "w", encoding="utf-8") as file:
                    file.write(text)
            env = os.environ | {"GITHUB_REF_TYPE": kind, "GITHUB_REF_NAME": ref}
            status = subprocess.run([SCRIPT], cwd=folder, env=env, capture_output=True, check=False).returncode
            after = {}
            for path in files:
                with open(os.path.join(folder, path), encoding="utf-8") as file:
                    after[path] = file.read()
        return status, after

    def refused(self, files, **ref):
        status, after = self.run_in(files, **ref)
        self.assertEqual((status, after), (1, files))

    def test_writes_the_version_of_the_tag(self):
        for tag in ("1.2.3", "1.2.3-rc.1"):
            with self.subTest(tag):
                written = {"src/demo.app.src": SEMVER.replace("semver", f'"{tag}"')}
                self.assertEqual(self.run_in({"src/demo.app.src": SEMVER}, ref=tag), (0, written))

    def test_a_branch_gets_a_version_that_is_never_released(self):
        _, after = self.run_in({"src/demo.app.src": SEMVER}, ref="main", kind="branch")
        self.assertIn('{vsn, "0.0.0-rehearsal"}', after["src/demo.app.src"])

    def test_leaves_mix_alone(self):
        files = {"mix.exs": "", "src/demo.app.src": SEMVER}
        self.assertEqual(self.run_in(files), (0, files))

    def test_refuses_a_tag_that_is_no_version(self):
        for tag in ("v1.2.3", "1.2", "1.2.3-$(id)", "1.2.3/&", "main"):
            with self.subTest(tag):
                self.refused({"src/demo.app.src": SEMVER}, ref=tag)

    def test_refuses_what_it_cannot_write_for_sure(self):
        self.refused({"src/demo.app.src": SEMVER.replace("semver", "git")})
        self.refused({"src/demo.app.src": SEMVER + SEMVER})
        self.refused({"src/demo.app.src": SEMVER, "src/other.app.src": SEMVER})
        self.refused({})


if __name__ == "__main__":
    unittest.main()

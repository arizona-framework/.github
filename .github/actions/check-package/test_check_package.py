"""Tests of check_package.py: python3 -B -m unittest test_check_package.py"""

import contextlib
import gzip
import io
import os
import subprocess
import tarfile
import tempfile
import unittest

import check_package

COMMITTED = ("README.md", "LICENSE.md", "rebar.config", "src/demo.erl", "include/demo.hrl",
             "priv/demo.js", "rebar.lock", "test/demo_tests.erl")
PACKED = ("README.md", "LICENSE.md", "rebar.config", "src/demo.erl", "include/demo.hrl", "priv/demo.js", "rebar.lock")


def tar(files):
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w") as archive:
        for path, body in files.items():
            info = tarfile.TarInfo(path)
            info.size = len(body)
            archive.addfile(info, io.BytesIO(body))
    return out.getvalue()


class Test(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(folder.name)
        subprocess.run(["git", "init", "-q"], check=True)

    def check(self, packed, committed=COMMITTED):
        """The exit status and the errors for a package with these files."""
        for path in committed:
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            with open(path, "w", encoding="utf-8"):
                pass
        subprocess.run(["git", "add", "--", *committed], check=True)
        with open("demo-1.0.0.tar", "wb") as file:
            file.write(tar({"contents.tar.gz": gzip.compress(tar(dict.fromkeys(packed, b"")))}))
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit) as end:
            check_package.main("demo-*.tar")
        errors = [line.removeprefix("::error::") for line in out.getvalue().splitlines() if "::error::" in line]
        return end.exception.code, errors

    def test_a_right_package(self):
        self.assertEqual(self.check(PACKED), (0, []))

    def test_what_is_missing(self):
        for path, error in {
            "README.md": "no README* in the package",
            "LICENSE.md": "no LICENSE* in the package",
            "src/demo.erl": "missing: src/demo.erl",
            "include/demo.hrl": "missing: include/demo.hrl",
            "priv/demo.js": "missing: priv/demo.js",
        }.items():
            with self.subTest(path):
                self.assertEqual(self.check([name for name in PACKED if name != path]), (1, [error]))

    def test_what_is_too_much(self):
        for path, error in {
            "src/demo.beam": "not committed: src/demo.beam",
            "test/demo_tests.erl": "doesn't belong in a package: test/demo_tests.erl",
        }.items():
            with self.subTest(path):
                self.assertEqual(self.check([*PACKED, path]), (1, [error]))

    def test_what_gleam_builds(self):
        gleam = ("README.md", "LICENSE.md", "gleam.toml", "src/demo.gleam")
        self.assertEqual(self.check([*gleam, "src/demo.erl", "src/demo.app.src", "include/demo_Type.hrl"], gleam), (0, []))
        self.assertEqual(self.check([*gleam, "src/demo.beam"], gleam), (1, ["not committed: src/demo.beam"]))

    def test_only_gleam_may_build_sources(self):
        self.assertEqual(self.check([*PACKED, "src/more.erl"]), (1, ["not committed: src/more.erl"]))

    def test_not_one_package(self):
        self.check(PACKED)
        for pattern in ("none-*.tar", "*"):
            with self.subTest(pattern), self.assertRaisesRegex(SystemExit, "expected one package"):
                check_package.main(pattern)


if __name__ == "__main__":
    unittest.main()

"""Tests of check_release.py against a Hex that runs here: python3 -B test_check_release.py"""

import gzip
import hashlib
import http.server
import io
import json
import os
import tarfile
import tempfile
import threading
import unittest

import check_release
from check_release import Failed

APP = b'{application, demo, [\n  %% a "comment"\n  {vsn, semver}, {env, []}, {links, [{"A", "b"}]}]}.\n'
PACKED_APP = b'{application,demo,[{vsn,"1.0.0"},{env,[]},{links,[{"A","b"}]}]}.\n'
CONFIG = b'{deps, [{fs, "~> 1.0"}, {arizona, "0.6.0"}]}.\n'
FILES = {"rebar.config": CONFIG, "src/demo.erl": b"-module(demo).\n", "src/demo.app.src": PACKED_APP}


def metadata(version="1.0.0", fs="~> 1.0", name="demo", app="demo", tool="rebar3", repository="hexpm", extra=""):
    return f"""{{<<"name">>,<<"{name}">>}}.
{{<<"app">>,<<"{app}">>}}.
{{<<"version">>,<<"{version}">>}}.
{{<<"build_tools">>,[<<"{tool}">>]}}.
{{<<"requirements">>,[{{<<"fs">>,[{{<<"app">>,<<"fs">>}},{{<<"optional">>,false}},
  {{<<"requirement">>,<<"{fs}">>}},{{<<"repository">>,<<"{repository}">>}}]}}]}}.
{extra}"""


def tar(files, mode="w", link=None):
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode=mode) as archive:
        for path, body in files.items():
            info = tarfile.TarInfo(path)
            info.size = len(body)
            archive.addfile(info, io.BytesIO(body))
        if link:
            info = tarfile.TarInfo(link)
            info.type, info.linkname = tarfile.SYMTYPE, "/etc/passwd"
            archive.addfile(info)
    return out.getvalue()


def package(files=None, meta=None, link=None, parts=None):
    contents = gzip.compress(tar(files or FILES, link=link))
    meta = (meta or metadata()).encode()
    outer = {"VERSION": b"3", "CHECKSUM": b"x", "metadata.config": meta, "contents.tar.gz": contents}
    return tar(outer | (parts or {}))


class Hex(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def answer(self, status, body=b"", **headers):
        self.send_response(status)
        for key, value in headers.items():
            self.send_header(key, value)
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        hub = self.server
        if self.path.startswith("/tarballs/"):
            self.answer(200, hub.there) if hub.there else self.answer(404)
        else:
            self.answer(200, json.dumps({"has_docs": hub.has_docs}).encode())


class Test(unittest.TestCase):
    def setUp(self):
        hub = self.hub = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Hex)
        hub.there, hub.has_docs = None, True
        threading.Thread(target=hub.serve_forever, daemon=True).start()
        self.addCleanup(hub.server_close)
        self.addCleanup(hub.shutdown)
        url = f"http://127.0.0.1:{hub.server_port}"
        check_release.API, check_release.REPO = f"{url}/api", url

        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(folder.name)
        os.mkdir("src")
        for path, body in (FILES | {"src/demo.app.src": APP}).items():
            with open(path, "wb") as file:
                file.write(body)
        os.environ.update(GITHUB_REF_TYPE="tag", GITHUB_REF_NAME="1.0.0", GITHUB_SHA="abc")

    def compare(self, tarball=None, version="1.0.0"):
        return "\n".join(check_release.compare(tarball or package(), "demo", version))

    def refused(self, message, *args, **kwargs):
        with self.assertRaisesRegex(Failed, message):
            self.compare(*args, **kwargs)

    def test_new(self):
        self.assertIn(hashlib.sha256(package()).hexdigest(), self.compare())

    def test_rehearsal_on_a_branch(self):
        os.environ["GITHUB_REF_TYPE"] = "branch"
        self.hub.there = package(FILES | {"src/demo.erl": b"other"})
        self.assertIn("Nothing is published", self.compare())
        self.refused("differs from the tag", package(FILES | {"src/demo.erl": b"evil"}))

    def test_already_there(self):
        self.hub.there = package()
        self.assertIn("on Hex already", self.compare())

    def test_docs_are_missing(self):
        self.hub.there, self.hub.has_docs = package(), False
        self.refused("without its docs")

    def test_another_package_is_there(self):
        self.hub.there = package(FILES | {"src/demo.erl": b"other"})
        self.refused("on Hex already, and it is not this")

    def test_tampered_packages(self):
        app = PACKED_APP.replace(b"{env,[]}", b"{env,[{a,b}]}")
        for message, tarball in {
            "differs from the tag: src/demo.erl": package(FILES | {"src/demo.erl": b"evil"}),
            "not in the tag: src/more.erl": package(FILES | {"src/more.erl": b""}),
            "more than the version": package(FILES | {"src/demo.app.src": app}),
            "more than the version differs from the tag: src/demo.app.src": package(
                FILES | {"src/demo.app.src": PACKED_APP.replace(b"1.0.0", b"1.0.1")}
            ),
            "not a plain file": package(link="src/link"),
            "doesn't name the dependency fs >= 0": package(meta=metadata(fs=">= 0")),
            "doesn't name the dependency fs ~> 1.0": package(meta=metadata(repository="other")),
            "the package is other": package(meta=metadata(name="other")),
            "the package is demo with the application other": package(meta=metadata(app="other")),
            "unexpected build tools": package(meta=metadata(tool="make")),
            "unexpected parts": package(parts={"more": b""}),
            "the package is 1.0.1": package(meta=metadata(version="1.0.1")),
            "stands twice": package(meta=metadata(extra='{<<"app">>,<<"demo">>}.')),
        }.items():
            with self.subTest(message):
                self.refused(message, tarball)

    def test_version_is_the_tags(self):
        self.refused("the tag 1.0.1", version="1.0.1")

    def test_terms(self):
        self.assertEqual(
            check_release.terms(r"""{a, 'B c', "x\"y" "z", <<"\x{e9}"/utf8>>, <<>>, [1, {}]}. % end"""),
            [("a", "B c", 'x"yz', "é", "", ["1", ()])],
        )
        for broken in ("{a", "{a}", "[a}.", "{a, b", "a, b."):
            with self.subTest(broken), self.assertRaises(Failed):
                check_release.terms(broken)


if __name__ == "__main__":
    unittest.main()

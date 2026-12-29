"""Tests of check_doc_links.py: python3 -B -m unittest test_check_doc_links.py"""

import contextlib
import io
import pathlib
import tempfile
import unittest

import check_doc_links


class Test(unittest.TestCase):
    def check(self, link, tag='<a href="{}">'):
        """The exit status and the errors for a page with this link."""
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            (root / "guides").mkdir()
            (root / "guides" / "index.html").write_text('<h1 id="start"><h2 id="two words">')
            (root / "guides" / "a b.html").write_text("")
            (root / "style.css").write_text("")
            (root / "sub").mkdir()
            (root / "sub" / "page.html").write_text('<p id="here"><a name="old">' + tag.format(link))
            out = io.StringIO()
            with contextlib.redirect_stdout(out), self.assertRaises(SystemExit) as end:
                check_doc_links.main(folder)
        return end.exception.code, out.getvalue().strip()

    def test_links_that_lead_somewhere(self):
        for link in (
            "../guides/index.html", "../guides/index.html#start", "../guides/", "/guides/index.html#start",
            "../guides/index.html#two%20words",
            "../guides/a%20b.html", "../style.css", "../style.css?v=1#x", "#here", "#old", "#top", "#", "page.html#here",
            "https://example.org/none", "//example.org/none", "mailto:a@example.org", "../docs_config.js",
        ):
            with self.subTest(link):
                self.assertEqual(self.check(link), (0, "3 pages, no broken link"))

    def test_links_that_lead_nowhere(self):
        for link, why in {
            "none.html": "no such file",
            "../guides/none.css": "no such file",
            "/none.html": "no such file",
            "../sub/": "no such file",
            "#none": "no such anchor",
            "../guides/index.html#none": "no such anchor",
        }.items():
            with self.subTest(link):
                self.assertEqual(self.check(link), (1, f"::error::sub/page.html: {link}: {why}"))

    def test_images_and_scripts(self):
        self.assertEqual(self.check("../none.png", '<img src="{}">')[0], 1)
        self.assertEqual(self.check("../none.js", '<script src="{}"></script>')[0], 1)

    def test_no_pages(self):
        with tempfile.TemporaryDirectory() as folder, self.assertRaisesRegex(SystemExit, "no pages"):
            check_doc_links.main(folder)


if __name__ == "__main__":
    unittest.main()

"""Check the links between built HTML pages: check_doc_links.py FOLDER.

Every link to a local page, file or anchor must lead somewhere. Links to other
sites are not followed.
"""

import pathlib
import sys
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit

# hexdocs.pm serves it beside the published pages.
FROM_HEXDOCS = "docs_config.js"


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.links, self.anchors = set(), {"", "top"}
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.anchors.update(filter(None, (attrs.get("id"), attrs.get("name"))))
        self.links.update(filter(None, (attrs.get("href"), attrs.get("src"))))


def problem(link, page, root, pages):
    url = urlsplit(link)
    if url.scheme or url.netloc:
        return None
    path = unquote(url.path)
    base = root if path.startswith("/") else page.parent
    target = (base / path.lstrip("/")).resolve() if path else page
    if target.is_dir():
        target /= "index.html"
    if not target.is_file():
        return None if target.name == FROM_HEXDOCS else "no such file"
    if target in pages and unquote(url.fragment) not in pages[target].anchors:
        return "no such anchor"
    return None


def main(folder):
    root = pathlib.Path(folder).resolve()
    pages = {path: Page(path) for path in sorted(root.rglob("*.html"))}
    if not pages:
        sys.exit(f"no pages in {folder}")
    broken = [
        f"::error::{path.relative_to(root)}: {link}: {why}"
        for path, page in pages.items()
        for link in sorted(page.links)
        if (why := problem(link, path, root, pages))
    ]
    print("\n".join(broken) or f"{len(pages)} pages, no broken link")
    sys.exit(1 if broken else 0)


if __name__ == "__main__":
    main(sys.argv[1])

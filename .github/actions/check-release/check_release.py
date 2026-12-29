"""Compare a package with its tag and with Hex: check_release.py PACKAGE.

Runs from the root of a checkout of the tag. The package must hold what the tag
holds. If Hex has this version already, it must be the same package. Writes the
SHA-256 that hex.pm shows to the person who approves the release.
"""

import hashlib
import io
import json
import os
import re
import sys
import tarfile
import urllib.error
import urllib.parse
import urllib.request

API = "https://hex.pm/api"
REPO = "https://repo.hex.pm"
BUILD_FILES = {"gleam.toml": "gleam", "mix.exs": "mix", "rebar.config": "rebar3"}


class Failed(Exception):
    pass


# Erlang terms: metadata.config and .app.src

TOKEN = re.compile(
    r"""(?:\s|%[^\n]*)*(?:
        <<\s*"(?P<binary>(?:[^"\\]|\\.)*)"\s*(?:/utf8)?\s*>>
      | "(?P<string>(?:[^"\\]|\\.)*)"
      | '(?P<quoted>(?:[^'\\]|\\.)*)'
      | (?P<atom>[a-z][\w@]*)
      | (?P<number>-?\d+(?:\.\d+)?)
      | (?P<empty><<\s*>>)
      | (?P<mark>[{}\[\],.])
      | (?P<end>\Z)
    )""",
    re.VERBOSE | re.DOTALL,
)


def unescape(text):
    def one(match):
        if match[1]:
            return chr(int(match[1], 16))
        return {"n": "\n", "t": "\t", "r": "\r", "s": " "}.get(match[2], match[2])

    return re.sub(r"\\(?:x\{([0-9A-Fa-f]+)\}|(.))", one, text, flags=re.DOTALL)


def terms(text):
    """The terms of a file. Atoms and strings both become str, lists list."""
    tokens, place = [], 0
    while True:
        match = TOKEN.match(text, place)
        if not match:
            raise Failed(f"can't read the Erlang term at {text[place:place + 40]!r}")
        place, kind = match.end(), match.lastgroup
        if kind == "end":
            break
        value = match[kind]
        if kind in ("binary", "string", "quoted"):
            value = unescape(value)
        tokens.append(("mark", value) if kind == "mark" else ("value", "" if kind == "empty" else value))
    tokens.reverse()

    def take(mark):
        if not tokens or tokens.pop() != ("mark", mark):
            raise Failed(f"can't read an Erlang term, expected {mark}")

    def term():
        if not tokens:
            raise Failed("an Erlang term ends too early")
        kind, value = tokens.pop()
        if kind == "value":
            # "a" "b" is one string.
            while tokens and tokens[-1][0] == "value":
                value += tokens.pop()[1]
            return value
        close = {"{": "}", "[": "]"}.get(value)
        if not close:
            raise Failed(f"can't read an Erlang term, unexpected {value}")
        items = []
        while tokens and tokens[-1] != ("mark", close):
            items.append(term())
            if tokens and tokens[-1] != ("mark", close):
                take(",")
        take(close)
        return tuple(items) if close == "}" else items

    found = []
    while tokens:
        found.append(term())
        take(".")
    return found


def pairs(items, where):
    """A property list as a dict. A key given twice could be read in two ways."""
    result = {}
    for item in items:
        if not (isinstance(item, tuple) and len(item) == 2 and isinstance(item[0], str)):
            raise Failed(f"unexpected entry in {where}: {item!r}")
        if item[0] in result:
            raise Failed(f"{item[0]} stands twice in {where}")
        result[item[0]] = item[1]
    return result


# The package


def unpack(tarball):
    """The files and the metadata of a package."""
    with tarfile.open(fileobj=io.BytesIO(tarball)) as outer:
        names = sorted(outer.getnames())
        if names != ["CHECKSUM", "VERSION", "contents.tar.gz", "metadata.config"]:
            raise Failed(f"unexpected parts in the package: {names}")
        metadata = outer.extractfile("metadata.config").read().decode()
        contents = outer.extractfile("contents.tar.gz").read()
    files = {}
    with tarfile.open(fileobj=io.BytesIO(contents), mode="r:gz") as inner:
        for member in inner:
            if member.isdir():
                continue
            if not member.isfile() or member.name in files:
                raise Failed(f"not a plain file, or twice in the package: {member.name}")
            files[member.name] = inner.extractfile(member).read()
    metadata = pairs(terms(metadata), "the metadata")
    metadata["requirements"] = requirements(metadata.get("requirements", []))
    return files, metadata


def requirements(items):
    """Dependencies by name. Mix writes a list, the others name and list."""
    result = {}
    for item in items:
        name, entry = item if isinstance(item, tuple) else (None, item)
        entry = pairs(entry, "the requirements")
        name = name or entry.get("name")
        if name in result:
            raise Failed(f"{name} is required twice")
        result[name] = entry
    return result


def same(one, other):
    """Whether two packages say the same, whatever the order of their metadata."""

    def ordered(package):
        files, metadata = package
        metadata = dict(metadata)
        for key in ("files", "links", "build_tools"):
            if isinstance(metadata.get(key), list):
                metadata[key] = sorted(metadata[key], key=repr)
        return files, metadata

    return ordered(one) == ordered(other)


def app_without_version(source, path):
    found = terms(source.decode())
    if len(found) != 1 or len(found[0]) != 3 or found[0][0] != "application":
        raise Failed(f"{path} isn't an application")
    values = pairs(found[0][2], path)
    return values.pop("vsn", None), (found[0][1], values)


def check(files, metadata, name, version, root="."):
    """What the package says must be what the tag says."""
    if metadata.get("name") != name or metadata.get("app") != name:
        raise Failed(f"the package is {metadata.get('name')} with the application {metadata.get('app')}, not {name}")
    if metadata.get("version") != version:
        raise Failed(f"the package is {metadata.get('version')}, the tag {version}")

    manifest = next((file for file in BUILD_FILES if file in files), None)
    if not manifest:
        raise Failed("the package has no file of a build tool")
    if metadata.get("build_tools") != [BUILD_FILES[manifest]]:
        raise Failed(f"unexpected build tools: {metadata.get('build_tools')}")

    generated = []
    for path, packed in sorted(files.items()):
        committed = os.path.join(root, path)
        if not os.path.isfile(committed):
            # check_package.py has refused every other file that isn't committed.
            if manifest != "gleam.toml":
                raise Failed(f"not in the tag: {path}")
            generated.append(path)
            continue
        with open(committed, "rb") as file:
            tagged = file.read()
        if packed == tagged:
            continue
        # rebar3 writes the version into it, and the file anew.
        if path != f"src/{name}.app.src":
            raise Failed(f"differs from the tag: {path}")
        packed_version, packed_app = app_without_version(packed, path)
        if packed_version != version or packed_app != app_without_version(tagged, path)[1]:
            raise Failed(f"more than the version differs from the tag: {path}")

    with open(os.path.join(root, manifest), encoding="utf-8") as file:
        declared = file.read()
    for dependency, entry in metadata["requirements"].items():
        wanted = entry.get("requirement")
        line = rf"(?<!\w){re.escape(str(dependency))}(?!\w)[^\"\n]*\"{re.escape(str(wanted))}\""
        if entry.get("repository", "hexpm") != "hexpm" or not re.search(line, declared):
            raise Failed(f"{manifest} doesn't name the dependency {dependency} {wanted}")
    return generated


# Hex


def request(url, missing=()):
    """The answer's body, or None for a status in `missing`."""
    headers = {"user-agent": "arizona-framework-check-release", "accept": "application/json"}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as answer:
            return answer.read()
    except urllib.error.HTTPError as error:
        if error.code in missing:
            return None
        text = error.read(2000).decode(errors="replace")
        raise Failed(f"{urllib.parse.urlsplit(url).netloc} answered {error.code}: {text}") from None
    except OSError as error:
        raise Failed(f"no answer from {urllib.parse.urlsplit(url).netloc}: {error}") from None


def compare(package, name, version):
    """Returns the lines for the run's summary."""
    ours = unpack(package)
    generated = check(*ours, name, version)

    if os.environ["GITHUB_REF_TYPE"] != "tag":
        return [f"A rehearsal on `{os.environ['GITHUB_REF_NAME']}`: the package is what the commit holds. Nothing is published."]

    there = request(f"{REPO}/tarballs/{name}-{version}.tar", missing=(403, 404))
    if there is not None:
        if not same(ours, unpack(there)):
            raise Failed(f"{name} {version} is on Hex already, and it is not this package")
        if not json.loads(request(f"{API}/packages/{name}/releases/{version}"))["has_docs"]:
            raise Failed(f"{name} {version} is on Hex without its docs: publish them by hand, `hex publish docs`")
        return [f"{name} {version} is on Hex already, and it is the tag's."]

    lines = [
        f"**{name} {version}** is what the tag holds. On hex.pm, before you approve, compare:",
        "",
        f"- Package SHA-256: `{hashlib.sha256(package).hexdigest()}`",
        f"- Tag `{os.environ['GITHUB_REF_NAME']}`, commit `{os.environ['GITHUB_SHA']}`",
    ]
    if generated:
        lines.append(f"- Generated by Gleam, so not compared with the tag: {len(generated)} files")
    return lines


def main(package):
    with open(package, "rb") as file:
        package = file.read()
    name = os.environ["GITHUB_REPOSITORY"].split("/")[1]
    if os.environ["GITHUB_REF_TYPE"] == "tag":
        version = os.environ["GITHUB_REF_NAME"]
    else:
        version = unpack(package)[1].get("version")
    lines = compare(package, name, version)
    print("\n".join(lines))
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
        summary.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    try:
        main(*sys.argv[1:])
    except Failed as failed:
        message = str(failed).replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
        sys.exit(f"::error::{message}")

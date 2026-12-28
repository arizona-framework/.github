"""Check what a Hex package holds: check_package.py TARBALL, from the repository's root.

It must hold the README, the license and every committed file of the code
directories, and nothing that isn't committed or doesn't belong in a package.
"""

import fnmatch
import glob
import io
import subprocess
import sys
import tarfile

CODE = ("src/", "include/", "priv/", "lib/")
REQUIRED = ("README*", "LICENSE*")
ALLOWED = REQUIRED + (
    "CHANGELOG*", "rebar.config", "rebar.config.script", "rebar.lock",
    "mix.exs", ".formatter.exs", "gleam.toml",
)
# What `gleam export hex-tarball` compiles into the package.
GLEAM_BUILT = ("src/*.erl", "src/*.app.src", "include/*.hrl")


def matches(path, patterns):
    return any(fnmatch.fnmatchcase(path, pattern) for pattern in patterns)


def main(pattern):
    tarballs = glob.glob(pattern, recursive=True)
    if len(tarballs) != 1:
        sys.exit(f"expected one package at {pattern}, found {tarballs}")
    with tarfile.open(tarballs[0]) as outer:
        contents = outer.extractfile("contents.tar.gz").read()
    with tarfile.open(fileobj=io.BytesIO(contents), mode="r:gz") as inner:
        packed = {member.name for member in inner if not member.isdir()}
    listed = subprocess.run(
        ["git", "ls-files", "-z"], check=True, capture_output=True, text=True
    )
    committed = set(filter(None, listed.stdout.split("\0")))
    built = GLEAM_BUILT if "gleam.toml" in packed else ()

    problems = [
        f"no {name} in the package"
        for name in REQUIRED
        if not any(matches(path, (name,)) for path in packed)
    ]
    problems += [
        f"missing: {path}"
        for path in sorted(committed - packed)
        if path.startswith(CODE)
    ]
    for path in sorted(packed):
        if path not in committed and not matches(path, built):
            problems.append(f"not committed: {path}")
        elif not path.startswith(CODE) and not matches(path, ALLOWED):
            problems.append(f"doesn't belong in a package: {path}")

    print("\n".join(sorted(packed)))
    for problem in problems:
        print(f"::error::{problem}")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main(sys.argv[1])

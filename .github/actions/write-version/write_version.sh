#!/usr/bin/env bash
# Writes the version of the tag into src/*.app.src in place of `semver`, in this
# checkout only: hexpm/release-action wants to read a version there. Run from the
# repository's root, with the tag in GITHUB_REF_NAME. On a branch, for a rehearsal,
# it is a version that is never released.
set -euo pipefail

fail() {
  echo "::error::$1"
  exit 1
}

if [ "$GITHUB_REF_TYPE" = tag ]; then
  version=$GITHUB_REF_NAME
else
  version=0.0.0-rehearsal
fi
[[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.-]+)?$ ]] || fail "The tag $version isn't a version"

if [ -e mix.exs ]; then
  # check_release.py compares it with the tag.
  echo "mix.exs holds the version"
  exit 0
fi

files=(src/*.app.src)
[ "${#files[@]}" = 1 ] && [ -f "${files[0]}" ] || fail "Expected one src/*.app.src"
count=$({ grep -oF '{vsn, semver}' "${files[0]}" || true; } | wc -l)
[ "$count" = 1 ] || fail "Expected {vsn, semver} once in ${files[0]}, found it $count times"
sed -i "s/{vsn, semver}/{vsn, \"$version\"}/" "${files[0]}"
echo "${files[0]} has the version $version"

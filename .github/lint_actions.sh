#!/usr/bin/env bash
# Checks the steps of our composite actions: lint_actions.sh, from the repository's
# root. actionlint reads only workflows (https://github.com/rhysd/actionlint/issues/46),
# so each action goes to it as a workflow with the same inputs and steps. That covers
# the expressions, and the shell of the `run:` steps with shellcheck. The line numbers
# are those of the workflow made here, not of the file.
set -euo pipefail

command -v shellcheck >/dev/null || { echo "shellcheck is missing, actionlint would skip the shell"; exit 1; }

mapfile -t actions < <(git ls-files | grep -E '(^|/)action\.ya?ml$')
[ "${#actions[@]}" -gt 0 ] || { echo "no actions found"; exit 1; }

failed=0
for action in "${actions[@]}"; do
  yq '{
    "on": {"workflow_call": {"inputs": ((.inputs // {}) | map_values({"type": "string"}))}},
    "jobs": {"action": {"runs-on": "ubuntu-latest", "steps": .runs.steps}}
  }' "${action}" | actionlint -stdin-filename "${action}" - || failed=1

  # A workflow may leave `shell` out, an action may not.
  if [ "$(yq '[.runs.steps[] | select(has("run") and (has("shell") | not))] | length' "${action}")" != 0 ]; then
    echo "${action}: a step with \`run\` has no \`shell\`"
    failed=1
  fi

  while read -r script; do
    [ -x "$(dirname "${action}")/${script}" ] || [[ "${script}" == *.py && -f "$(dirname "${action}")/${script}" ]] || {
      echo "${action}: ${script} is not there, or can't be run"
      failed=1
    }
  done < <(grep -oP '\$\{?GITHUB_ACTION_PATH\}?/\K[^" ]+' "${action}")
done
echo "${#actions[@]} actions checked"
exit "${failed}"

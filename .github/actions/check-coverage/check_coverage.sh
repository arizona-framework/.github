#!/usr/bin/env bash
# Runs COMMAND, the tests and the coverage gate, and shows the coverage. It ends
# as COMMAND did, whatever happens to the report.
set -euo pipefail

# A restored build holds the logs and the coverage of an earlier run.
rm -rf _build/test/cover _build/test/logs
output="${RUNNER_TEMP}/check-coverage.log"
gate=0
bash -euo pipefail -c "${COMMAND}" 2>&1 | tee "${output}" || gate=$?
# After a failed test or a compile error there is nothing to say about
# lines, as not all tests have run. The words are rebar3's.
report="$(dirname "${BASH_SOURCE[0]}")/missed_lines.escript"
if [ "${gate}" -eq 0 ]; then
  "${report}" passed
elif grep -qE 'Requiring .+% coverage to pass' "${output}"; then
  "${report}" failed
fi || echo "::warning::The coverage could not be shown"
exit "${gate}"

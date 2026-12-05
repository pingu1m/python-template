#!/usr/bin/env bash
# Before the agent says it is done: if anything changed, the cheap gates and the tests must pass.
# The full gate (`uv run python -m tools.gate ci`) stays a once-per-milestone step; this is the cheap check.
set -uo pipefail
cd "${CLAUDE_PROJECT_DIR:-.}" || exit 0

if git diff --quiet HEAD 2>/dev/null && [ -z "$(git ls-files --others --exclude-standard)" ]; then
  exit 0
fi

run() {
  local name=$1
  shift
  if ! output=$("$@" 2>&1); then
    printf '%s failed:\n%s\n' "$name" "$(printf '%s\n' "$output" | tail -40)" >&2
    exit 2
  fi
}
run lint uv run --locked --quiet ruff check --output-format=concise .
run types uv run --locked --quiet basedpyright
run imports uv run --locked --quiet lint-imports --no-logo
run tidy uv run --locked --quiet python -m tools.gate tidy
run spec-evidence uv run --locked --quiet python -m tools.gate spec-evidence
run tests uv run --locked --quiet pytest -x -q
exit 0

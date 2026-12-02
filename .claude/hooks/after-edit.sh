#!/usr/bin/env bash
# After every edit: format, then lint. Exit 2 sends the problems back to the agent.
set -uo pipefail
cd "${CLAUDE_PROJECT_DIR:-.}" || exit 0

uv run --locked --quiet ruff format --quiet . >/dev/null 2>&1

if ! output=$(uv run --locked --quiet ruff check --quiet --output-format=concise . 2>&1); then
  printf '%s\n' "$output" | tail -40 >&2
  exit 2
fi
exit 0

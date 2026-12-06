#!/usr/bin/env bash
# After every edit: format, then lint. Exit 2 sends the problems back to the agent.
set -uo pipefail
# The tree the agent is in: `cwd` follows it into a worktree, $CLAUDE_PROJECT_DIR stays put.
input=$(cat)
dir=$(printf '%s' "$input" | sed -n 's/.*"cwd" *: *"\([^"]*\)".*/\1/p')
root=$(git -C "${dir:-${CLAUDE_PROJECT_DIR:-.}}" rev-parse --show-toplevel 2>/dev/null) || exit 0
cd "$root" || exit 0

uv run --locked --quiet ruff format --quiet . >/dev/null 2>&1

if ! output=$(uv run --locked --quiet ruff check --quiet --output-format=concise . 2>&1); then
  printf '%s\n' "$output" | tail -40 >&2
  exit 2
fi
exit 0

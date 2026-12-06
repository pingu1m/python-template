#!/usr/bin/env bash
# Before the agent says it is done: if anything changed, the gate's `fast` set must pass (the
# pre-push git hook runs the same set). The full gate stays a once-per-milestone step.
set -uo pipefail
# The tree the agent is in: `cwd` follows it into a worktree, $CLAUDE_PROJECT_DIR stays put.
input=$(cat)
dir=$(printf '%s' "$input" | sed -n 's/.*"cwd" *: *"\([^"]*\)".*/\1/p')
root=$(git -C "${dir:-${CLAUDE_PROJECT_DIR:-.}}" rev-parse --show-toplevel 2>/dev/null) || exit 0
cd "$root" || exit 0

if git diff --quiet HEAD 2>/dev/null && [ -z "$(git ls-files --others --exclude-standard)" ]; then
  exit 0
fi

# Exit 2 keeps the agent working, so a gate it can't fix would loop until the session runs out.
# After three blocks in a row in one session, let it stop and hand off (AGENTS.md, Context).
session=$(printf '%s' "$input" | sed -n 's/.*"session_id" *: *"\([^"]*\)".*/\1/p')
blocks_file="${TMPDIR:-/tmp}/claude-stop-blocks-${session//[^A-Za-z0-9_-]/_}"
if output=$(uv run --locked --quiet python -m tools.gate fast 2>&1); then
  rm -f "$blocks_file"
  exit 0
fi
blocks=$(cat "$blocks_file" 2>/dev/null || echo 0)
if [ "$blocks" -ge 3 ]; then
  rm -f "$blocks_file"
  echo "Gate still red after 3 tries. Write the handoff in the plan and stop." >&2
  exit 0
fi
echo $((blocks + 1)) >"$blocks_file"
printf 'the fast gate failed:\n%s\n' "$(printf '%s\n' "$output" | tail -40)" >&2
exit 2

#!/usr/bin/env bash
# Before the agent says it is done: if anything changed, the gate's `fast` set must pass (the
# pre-push git hook runs the same set). The full gate stays a once-per-milestone step.
set -uo pipefail
# The tree the agent is in: `cwd` follows it into a worktree, $CLAUDE_PROJECT_DIR stays put.
input=$(cat)
dir=$(printf '%s' "$input" | sed -n 's/.*"cwd" *: *"\([^"]*\)".*/\1/p')
root=$(git -C "${dir:-${CLAUDE_PROJECT_DIR:-.}}" rev-parse --show-toplevel 2>/dev/null) || exit 0
cd "$root" || exit 0
session=$(printf '%s' "$input" | sed -n 's/.*"session_id" *: *"\([^"]*\)".*/\1/p')
blocks_file="${TMPDIR:-/tmp}/claude-stop-blocks-${session//[^A-Za-z0-9_-]/_}"

# Check the final working tree against HEAD, including staged edits and new files.
# NUL delimiters keep a filename containing a newline from matching two rules.
run_fast=false
missing=""
while IFS= read -r -d '' path; do
  run_fast=true
  case "$path" in
    migrations/*.sql|src/*/shell/pg_store.py|src/*/shell/recorded.py) guide=docs/persistence.md ;;
    src/*/shell/telemetry.py) guide=docs/operations.md ;;
    contracts/api/*.openapi.json) guide=docs/persistence.md ;;
    ops/slo.yaml) guide=docs/slo.md ;;
    Dockerfile) guide=docs/release.md ;;
    scripts/dev/*|justfile|justfile.jinja) guide=docs/dev-flow.md ;;
    *) continue ;;
  esac
  case " $missing " in *" $guide "*) continue ;; esac
  if [ -s "$guide" ] && [ ! -L "$guide" ]; then
    if git diff --no-ext-diff --no-color -w --ignore-blank-lines HEAD -- "$guide" |
      grep '^@@' >/dev/null ||
      [ -n "$(git ls-files --others --exclude-standard -- "$guide")" ]; then
      continue
    fi
  fi
  missing="$missing $guide"
done < <(
  git diff --no-renames --name-only -z HEAD -- 2>/dev/null
  git ls-files --others --exclude-standard -z
)

docs_message="Use /update-docs to update:$missing"
failure=""
if "$run_fast" && ! output=$(uv run --locked --quiet python -m tools.gate fast 2>&1); then
  failure=$(printf 'the fast gate failed:\n%s\n' "$(printf '%s\n' "$output" | tail -40)")
fi
if [ -n "$missing" ]; then
  failure="${failure:+$failure$'\n'}$docs_message"
fi
if [ -z "$failure" ]; then
  rm -f "$blocks_file"
  exit 0
fi
blocks=$(cat "$blocks_file" 2>/dev/null || echo 0)
if [ "$blocks" -ge 3 ]; then
  rm -f "$blocks_file"
  [ -z "$missing" ] || printf '%s\n' "$docs_message" >&2
  echo "Gate still red after 3 tries. Write the handoff in the plan and stop." >&2
  exit 0
fi
echo $((blocks + 1)) >"$blocks_file"
printf '%s\n' "$failure" >&2
exit 2

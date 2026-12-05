# Skill evals

A skill earns its place only if agents do measurably better with it than without it
([docs/agent-setup.md](../docs/agent-setup.md#skills)). This folder holds a fixed task set per
in-house skill and an offline grader. CI checks that the task files are well formed and that the
grader catches each kind of shortfall (`tests/tools/test_skill_eval.py`). CI never runs an agent:
a real run needs a model call, so you run it by hand.

## `decider-core`

`decider-core/tasks.json` has three tasks: two **new behavior** tasks (`freeze-account`,
`deposit-cap`) that must touch the spec, the contract scenarios, the core and its tests, and one
**equivalence** task (`rename-helper`) that must leave specs, contracts and tests alone. For each
task, the grader checks the diff against the base commit:

- every path in `must_change` changed;
- no path in `must_not_change` changed (the no-go configs, the gate's own code);
- every string in `added_lines_contain` (the new error code, the new command names) is on an
  added line;
- `uv run python -m tools.gate ci` passes.

## Running it by hand

For each task, run it twice from a clean worktree of the same commit: once with the skill
available and once with `.claude/skills/decider-core/` removed from the worktree. Use the same
model and settings for both.

```bash
git worktree add ../eval-run main
cd ../eval-run && uv sync --locked
# Give the agent the task's "prompt" field. Approve the spec and contract edits it asks for.
# When it stops, commit everything it left:
git add specs contracts src tests && git commit -m "eval run"
uv run python -m tools.skill_eval evals/decider-core/tasks.json freeze-account main
```

Record the pass or fail of each run, and the reason the grader gives, in the PR that changes the
skill. Three tasks run once each is a smoke test, not a measurement: repeat each run at least three
times before claiming the skill helps, and grade with this script rather than with the agent that
did the work (an agent that grades its own run can quietly patch it).

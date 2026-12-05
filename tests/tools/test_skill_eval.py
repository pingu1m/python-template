"""The decider-core eval tasks are well formed, and the offline grader catches each shortfall."""

from pathlib import Path

import pytest

from tools import skill_eval

ROOT = Path(__file__).resolve().parents[2]
"""The repository root."""

TASKS = skill_eval.load_tasks(ROOT / "evals" / "decider-core" / "tasks.json")
"""The decider-core eval tasks."""

FREEZE = next(task for task in TASKS if task.id == "freeze-account")
"""A new-behavior task: spec, contracts, core and tests must all change."""

FREEZE_DIFF = [
    "specs/ledger.md",
    "contracts/ledger/basic.scenario",
    "src/ledger/core/account.py",
    "tests/core/test_account.py",
]
"""The changed paths of a run that does everything the freeze task asks."""

FREEZE_ADDED = [f"    {pattern}" for pattern in FREEZE.added_lines_contain]
"""Added lines of that run: each holds one of the task's own patterns."""


def test_every_task_is_well_formed() -> None:
    assert len({task.id for task in TASKS}) == len(TASKS) >= 3
    for task in TASKS:
        assert task.relation in skill_eval.RELATIONS, task.id
        assert task.prompt, task.id
        assert all((ROOT / path).exists() for path in task.must_change), task.id
        assert not set(task.must_change) & set(task.must_not_change), task.id


def test_a_run_that_does_what_the_task_asks_passes() -> None:
    assert skill_eval.grade(FREEZE, FREEZE_DIFF, FREEZE_ADDED) == []


@pytest.mark.parametrize("task", TASKS, ids=[task.id for task in TASKS])
def test_a_run_that_changes_nothing_fails(task: skill_eval.Task) -> None:
    assert skill_eval.grade(task, [], []) != []


@pytest.mark.parametrize(
    ("changed", "added", "problem"),
    [
        pytest.param(FREEZE_DIFF[1:], FREEZE_ADDED, "`specs/ledger.md` should change", id="spec"),
        pytest.param([*FREEZE_DIFF, "ruff.toml"], FREEZE_ADDED, "leave `ruff.toml`", id="no-go"),
        pytest.param([*FREEZE_DIFF, "tools/tidy.py"], FREEZE_ADDED, "leave `tools/`", id="gate"),
        pytest.param(
            FREEZE_DIFF, FREEZE_ADDED[1:], f"`{FREEZE.added_lines_contain[0]}`", id="first pattern"
        ),
    ],
)
def test_the_grader_catches_a_shortfall(changed: list[str], added: list[str], problem: str) -> None:
    problems = skill_eval.grade(FREEZE, changed, added)
    assert any(problem in line for line in problems), problems

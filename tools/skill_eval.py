"""Grade one agent run on a skill eval task, offline, from the commits it left.

    uv run python -m tools.skill_eval TASKS_FILE TASK_ID BASE

Diffs `HEAD` against `BASE` and checks that every path in `must_change` changed, no path in
`must_not_change` did, every string in `added_lines_contain` is on an added line, and the gate
passes. The run itself (an agent given the task's prompt, with and without the skill) happens by
hand; see evals/README.md. Nothing here calls a model.
"""

import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import cast

ROOT = Path(__file__).resolve().parent.parent
"""The repository root."""

ARGUMENTS = ("TASKS_FILE", "TASK_ID", "BASE")
"""The command-line arguments, in order."""

RELATIONS = frozenset({"equivalence", "same contract", "bug fix", "new behavior"})
"""The relations a change can declare, as `AGENTS.md` and the PR template name them."""


@dataclass(frozen=True, slots=True)
class Task:
    """One eval task: the prompt an agent gets and what its finished diff must show."""

    id: str
    relation: str
    prompt: str
    must_change: tuple[str, ...]
    must_not_change: tuple[str, ...]
    added_lines_contain: tuple[str, ...]


def load_tasks(path: Path) -> list[Task]:
    """Read the tasks of an eval file."""
    raw = cast("dict[str, list[dict[str, str | list[str]]]]", json.loads(path.read_text()))
    return [
        Task(
            id=str(task["id"]),
            relation=str(task["relation"]),
            prompt=str(task["prompt"]),
            must_change=tuple(task["must_change"]),
            must_not_change=tuple(task["must_not_change"]),
            added_lines_contain=tuple(task["added_lines_contain"]),
        )
        for task in raw["tasks"]
    ]


def grade(task: Task, changed: list[str], added: list[str]) -> list[str]:
    """Return every way a diff (changed paths, added lines) falls short of the task."""
    problems = [
        f"`{path}` should change and didn't"
        for path in task.must_change
        if not any(_under(name, path) for name in changed)
    ]
    problems += [
        f"`{name}` changed, but the task must leave `{path}` alone"
        for path in task.must_not_change
        for name in changed
        if _under(name, path)
    ]
    problems += [
        f"no added line contains `{text}`"
        for text in task.added_lines_contain
        if not any(text in line for line in added)
    ]
    return problems


def _under(name: str, path: str) -> bool:
    """Whether a changed file is `path` or lies inside the directory `path/`."""
    return name.startswith(path) if path.endswith("/") else name == path


def _git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout


def main(argv: list[str]) -> int:
    """Grade the run named in `argv` and return the process exit code."""
    if len(argv) != len(ARGUMENTS):
        _ = sys.stdout.write((__doc__ or "").split("\n\n")[1] + "\n")
        return 2
    tasks_file, task_id, base = argv[0], argv[1], argv[2]
    task = next(task for task in load_tasks(Path(tasks_file)) if task.id == task_id)
    changed = _git("diff", "--name-only", f"{base}...HEAD").splitlines()
    diff = _git("diff", f"{base}...HEAD").splitlines()
    added = [line[1:] for line in diff if line.startswith("+") and not line.startswith("+++")]
    problems = grade(task, changed, added)
    gate = subprocess.run([sys.executable, "-m", "tools.gate", "ci"], cwd=ROOT, check=False)
    if gate.returncode != 0:
        problems.append("the gate fails")
    for problem in problems:
        _ = sys.stdout.write(f"{task.id}: {problem}\n")
    _ = sys.stdout.write(f"{task.id}: {'failed' if problems else 'passed'}\n")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

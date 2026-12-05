"""Every invariant in `specs/` must name evidence that exists.

In each spec package, a table whose header has an `Evidence` column lists invariants. Every row
must name at least one piece of evidence in backticks: a test, law or class (which must be defined
as `def name` or `class name` under src/ or tests/) or a path (which must exist). Every spec must
also contain a `replay-matches` invariant, because every domain in this template is event-sourced.
Files whose name starts with `_`, such as `specs/_template.md`, are templates, not specs.
"""

import re
from pathlib import Path

REQUIRED_INVARIANT = "replay-matches"
"""The invariant every spec must contain: replaying the event log reproduces the state."""

CODE_DIRS = ("src", "tests")
"""Where cited tests, laws and classes must be defined."""


def check(root: Path) -> list[str]:
    """Return every invariant without evidence and every cited name that does not exist."""
    defined = _defined_names(root)
    problems: list[str] = []
    for spec in sorted((root / "specs").glob("*.md")):
        if spec.name == "README.md" or spec.name.startswith("_"):
            continue
        shown = spec.relative_to(root)
        rows = evidence_rows(spec.read_text())
        if not any(invariant == REQUIRED_INVARIANT for invariant, _ in rows):
            problems.append(f"{shown}: missing the `{REQUIRED_INVARIANT}` invariant")
        for invariant, cell in rows:
            names = cell.split("`")[1::2]
            if not names:
                problems.append(f"{shown}: invariant `{invariant}` names no evidence")
            for name in names:
                exists = (root / name).exists() if "/" in name else name in defined
                if not exists:
                    problems.append(f"{shown}: `{invariant}` cites `{name}`, which does not exist")
    return problems


def evidence_rows(text: str) -> list[tuple[str, str]]:
    """Return `(invariant id, evidence cell)` for each row of a table with an Evidence column."""
    rows: list[tuple[str, str]] = []
    column: int | None = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line.startswith("|"):
            column = None
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if all(set(cell) <= set("-: ") for cell in cells):
            continue
        if column is None:
            column = cells.index("Evidence") if "Evidence" in cells else None
        elif column < len(cells):
            rows.append((cells[0].strip("`"), cells[column]))
    return rows


def _defined_names(root: Path) -> set[str]:
    pattern = re.compile(r"^\s*(?:async\s+)?(?:def|class)\s+(\w+)", re.MULTILINE)
    names: set[str] = set()
    for directory in CODE_DIRS:
        for path in (root / directory).rglob("*.py"):
            names.update(pattern.findall(path.read_text()))
    return names

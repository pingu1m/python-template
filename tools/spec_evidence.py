"""Every invariant in `specs/` must name evidence that exists.

In each spec package, a table whose header has an `Evidence` column lists invariants. Every row
must name at least one piece of evidence in backticks: a test, law or class (which must be defined
as `def name` or `class name` under src/ or tests/) or a path (which must exist). Every spec must
also contain a `replay-matches` invariant, because every domain in this template is event-sourced.
Files whose name starts with `_`, such as `specs/_template.md`, are templates, not specs.

A cited name must be defined exactly once and cited by one spec only, so a new spec can't pass on
another domain's tests and a duplicate name can't hide which test is meant.

A spec whose header says `**Status:** draft` is a spec PR merged before its implementation: the
evidence it names that does not exist yet is reported as pending, not as a failure. Everything
else stays strict for a draft too (each row names evidence, `replay-matches` exists, names are
unambiguous). Any other status, or none, is checked strictly, so a spec can't be approved with
evidence that doesn't exist.
"""

import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

REQUIRED_INVARIANT = "replay-matches"
"""The invariant every spec must contain: replaying the event log reproduces the state."""

CODE_DIRS = ("src", "tests")
"""Where cited tests, laws and classes must be defined."""

DRAFT = "draft"
"""The spec status under which evidence that does not exist yet is pending, not missing."""

STATUS_LINE = re.compile(r"^\W*Status:\W*(\w+)", re.MULTILINE)
"""The spec header's status line, such as `- **Status:** approved`."""


@dataclass(frozen=True, slots=True)
class Review:
    """What spec-evidence found: failures, and the evidence draft specs still wait for."""

    problems: list[str] = field(default_factory=list[str])
    pending: list[str] = field(default_factory=list[str])


def check(root: Path) -> list[str]:
    """Return every invariant without evidence and every cited name that does not exist."""
    return review(root).problems


def pending(root: Path) -> list[str]:
    """Return the evidence that draft specs name and that does not exist yet."""
    return review(root).pending


def review(root: Path) -> Review:
    """Check every spec; evidence a draft spec names that does not exist yet is pending."""
    definitions = _defined_names(root)
    found = Review()
    citing_specs: dict[str, set[str]] = {}
    for spec in spec_files(root):
        shown = str(spec.relative_to(root))
        text = spec.read_text()
        rows = evidence_rows(text)
        missing = found.pending if spec_status(text) == DRAFT else found.problems
        if not any(invariant == REQUIRED_INVARIANT for invariant, _ in rows):
            found.problems.append(f"{shown}: missing the `{REQUIRED_INVARIANT}` invariant")
        for invariant, cell in rows:
            names = cell.split("`")[1::2]
            if not names:
                found.problems.append(f"{shown}: invariant `{invariant}` names no evidence")
            for name in names:
                count = int((root / name).exists()) if "/" in name else definitions[name]
                if "/" not in name:
                    citing_specs.setdefault(name, set()).add(shown)
                if count == 0:
                    missing.append(f"{shown}: `{invariant}` cites `{name}`, which does not exist")
                elif count > 1:
                    found.problems.append(
                        f"{shown}: `{invariant}` cites `{name}`, defined {count} times"
                    )
    found.problems.extend(
        f"`{name}` is cited by {', '.join(sorted(specs))}; each spec needs its own evidence"
        for name, specs in sorted(citing_specs.items())
        if len(specs) > 1
    )
    return found


def spec_files(root: Path) -> list[Path]:
    """Every spec under `specs/`, leaving out its README and templates such as `_template.md`."""
    specs = sorted((root / "specs").glob("*.md"))
    return [spec for spec in specs if spec.name != "README.md" and not spec.name.startswith("_")]


def spec_status(text: str) -> str:
    """The status a spec's header declares, lowercased; empty when it declares none."""
    found = STATUS_LINE.search(text)
    return found.group(1).lower() if found else ""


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


def _defined_names(root: Path) -> Counter[str]:
    pattern = re.compile(r"^\s*(?:async\s+)?(?:def|class)\s+(\w+)", re.MULTILINE)
    names: Counter[str] = Counter()
    for directory in CODE_DIRS:
        for path in (root / directory).rglob("*.py"):
            names.update(pattern.findall(path.read_text()))
    return names

"""Every row of an evidence table in `specs/` must name evidence that exists.

In each spec package, a table whose header has an `Evidence` column lists invariants or
requirements, a `Pinned by` column edge cases and a `Check` column non-functional rows; messages
call any of them a "row". Every row must name at least one piece of evidence in
backticks: a test, law or class (which must be defined as `def name` or `class name` under src/ or
tests/) or a path from the repository root (which must exist). A backticked token that is neither
an identifier nor a path, such as `2^64 - 1`, is prose and names nothing. Every spec must also
contain a `replay-matches` row, because every domain in this template is event-sourced. Files
whose name starts with `_`, such as `specs/_template.md`, are templates, not specs.

A cited name must be defined exactly once and cited by one spec only, so a new spec can't pass on
another domain's tests and a duplicate name can't hide which test is meant.

A spec whose header says `**Status:** draft` is a spec PR merged before its implementation: the
evidence it names that does not exist yet is reported as pending, not as a failure. Everything
else stays strict for a draft too (each row names evidence, `replay-matches` exists, names are
unambiguous). Any other status, or none, is checked strictly, so a spec can't be approved with
evidence that doesn't exist.

A spec PR that changes an approved spec keeps it approved and starts each new row's Evidence cell
with `pending:`: only that row's missing evidence is pending, and every other row stays strict. A
cited `*.pending` file (a scenario no test runs yet) counts as missing, so only a pending row may
cite one. A pending row whose evidence all exists fails, so the implementation PR drops the marker.
"""

import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

REQUIRED_INVARIANT = "replay-matches"
"""The row every spec must contain: replaying the event log reproduces the state."""

CODE_DIRS = ("src", "tests")
"""Where cited tests, laws and classes must be defined."""

DRAFT = "draft"
"""The spec status under which evidence that does not exist yet is pending, not missing."""

PENDING_MARK = "pending:"
"""Opens the Evidence cell of a row whose evidence the spec's next version still waits for."""

PENDING_SUFFIX = ".pending"
"""Ends a contract file of the spec's next version, such as a `desk.scenario.pending` scenario."""

EVIDENCE_TOKEN = re.compile(r"[A-Za-z_]\w*|[\w.-]*/[\w./-]*")
"""A backticked token that names evidence: an identifier, or a path with at least one `/`."""

EVIDENCE_COLUMNS = ("Evidence", "Pinned by", "Check")
"""Headers of a column that cites evidence: requirements and invariants, edge cases, and
non-functional rows."""

STATUS_LINE = re.compile(r"^\W*Status:\W*(\w+)", re.MULTILINE)
"""The spec header's status line, such as `- **Status:** approved`."""


@dataclass(frozen=True, slots=True)
class Review:
    """What spec-evidence found: failures, and the evidence drafts and pending rows wait for."""

    problems: list[str] = field(default_factory=list[str])
    pending: list[str] = field(default_factory=list[str])


def check(root: Path) -> list[str]:
    """Return every row without evidence and every cited name that does not exist."""
    return review(root).problems


def pending(root: Path) -> list[str]:
    """Return the evidence that draft specs and pending rows name and that does not exist yet."""
    return review(root).pending


def review(root: Path) -> Review:
    """Check every spec; missing evidence of a draft spec or a pending row is pending."""
    definitions = _defined_names(root)
    found = Review()
    citing_specs: dict[str, set[str]] = {}
    for spec in spec_files(root):
        shown = str(spec.relative_to(root))
        text = spec.read_text()
        rows = evidence_rows(text)
        draft = spec_status(text) == DRAFT
        if not any(row == REQUIRED_INVARIANT for row, _ in rows):
            found.problems.append(f"{shown}: missing the `{REQUIRED_INVARIANT}` row")
        for row, cell in rows:
            waiting = cell.startswith(PENDING_MARK)
            missing = found.pending if draft or waiting else found.problems
            names = evidence_names(cell)
            if not names:
                found.problems.append(f"{shown}: row `{row}` names no evidence")
            absent = 0
            for name in names:
                count = _count(root, name, definitions)
                if "/" not in name:
                    citing_specs.setdefault(name, set()).add(shown)
                if count == 0:
                    absent += 1
                    missing.append(f"{shown}: row `{row}` cites `{name}`, {_absence(name)}")
                elif count > 1:
                    found.problems.append(
                        f"{shown}: row `{row}` cites `{name}`, defined {count} times"
                    )
            if waiting and names and not absent:
                marked = f"{shown}: row `{row}` is marked `{PENDING_MARK}`"
                found.problems.append(f"{marked} but all its evidence exists; drop the marker")
    found.problems.extend(
        f"`{name}` is cited by {', '.join(sorted(specs))}; each spec needs its own evidence"
        for name, specs in sorted(citing_specs.items())
        if len(specs) > 1
    )
    return found


def _count(root: Path, name: str, definitions: Counter[str]) -> int:
    """How often `name` is defined; a path counts once if it exists, and a pending file never."""
    if "/" not in name:
        return definitions[name]
    return int((root / name).exists() and not name.endswith(PENDING_SUFFIX))


def _absence(name: str) -> str:
    """Why a cited name counts as missing."""
    if name.endswith(PENDING_SUFFIX):
        return "which waits for the next version"
    if "/" in name:
        return "which does not exist (paths start at the repository root)"
    return "which does not exist"


def evidence_names(cell: str) -> list[str]:
    """The backticked tokens of an Evidence cell that name evidence: identifiers and paths."""
    return [token for token in cell.split("`")[1::2] if EVIDENCE_TOKEN.fullmatch(token)]


def spec_files(root: Path) -> list[Path]:
    """Every spec under `specs/`, leaving out its README and templates such as `_template.md`."""
    specs = sorted((root / "specs").glob("*.md"))
    return [spec for spec in specs if spec.name != "README.md" and not spec.name.startswith("_")]


def spec_status(text: str) -> str:
    """The status a spec's header declares, lowercased; empty when it declares none."""
    found = STATUS_LINE.search(text)
    return found.group(1).lower() if found else ""


def evidence_rows(text: str) -> list[tuple[str, str]]:
    """Return `(row id, evidence cell)` for each row of a table with an evidence column."""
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
            column = next(
                (index for index, cell in enumerate(cells) if cell in EVIDENCE_COLUMNS), None
            )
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

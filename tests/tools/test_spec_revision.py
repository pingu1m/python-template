"""A released spec's next version: its new rows wait, every approved row stays strict.

A spec PR for an approved spec keeps `**Status:** approved` and marks each new row's Evidence
cell `pending:`; new scenarios wait as `*.scenario.pending`
(docs/spec-governance.md#changing-an-approved-spec).
"""

from pathlib import Path

import pytest

from tools import gate, spec_evidence

SPEC_HEADER = "- **Status:** approved\n\n| Id | Invariant | Evidence |\n|---|---|---|\n"
"""An approved spec's header and the top of its invariant table."""

REPLAY_ROW = "| `replay-matches` | replay equals state | property `test_replay` |\n"
"""An approved row whose evidence exists in the scratch repository."""


def _repo(root: Path, rows: str) -> Path:
    """A repository with one test, `test_replay`, and an approved spec with the given rows."""
    (root / "tests").mkdir()
    _ = (root / "tests" / "test_a.py").write_text("def test_replay() -> None: ...\n")
    (root / "specs").mkdir()
    _ = (root / "specs" / "a.md").write_text(SPEC_HEADER + REPLAY_ROW + rows)
    return root


def test_a_pending_row_of_an_approved_spec_waits_for_its_evidence(tmp_path: Path) -> None:
    rows = "| `desk` | r | pending: property `test_later`, `contracts/a/desk.scenario.pending` |\n"
    root = _repo(tmp_path, rows)
    (root / "contracts" / "a").mkdir(parents=True)
    _ = (root / "contracts" / "a" / "desk.scenario.pending").write_text("")
    found = spec_evidence.review(root)
    assert found.problems == []
    assert found.pending == [
        "specs/a.md: row `desk` cites `test_later`, which does not exist",
        (
            "specs/a.md: row `desk` cites `contracts/a/desk.scenario.pending`, which waits for"
            " the next version"
        ),
    ]


def test_only_a_pending_row_may_cite_a_pending_scenario(tmp_path: Path) -> None:
    root = _repo(tmp_path, "| `desk` | r | contract `contracts/a/desk.scenario.pending` |\n")
    (root / "contracts" / "a").mkdir(parents=True)
    _ = (root / "contracts" / "a" / "desk.scenario.pending").write_text("")
    assert spec_evidence.check(root) == [
        (
            "specs/a.md: row `desk` cites `contracts/a/desk.scenario.pending`, which waits for"
            " the next version"
        )
    ]


def test_a_pending_row_whose_evidence_all_exists_must_drop_the_marker(tmp_path: Path) -> None:
    rows = "| `desk` | r | pending: property `test_replay` |\n"
    assert spec_evidence.check(_repo(tmp_path, rows)) == [
        "specs/a.md: row `desk` is marked `pending:` but all its evidence exists; drop the marker"
    ]


def test_approved_rows_stay_strict_beside_a_pending_row(tmp_path: Path) -> None:
    rows = "| `desk` | r | pending: `test_later` |\n| `old` | r | property `test_gone` |\n"
    found = spec_evidence.review(_repo(tmp_path, rows))
    assert found.problems == ["specs/a.md: row `old` cites `test_gone`, which does not exist"]
    assert found.pending == ["specs/a.md: row `desk` cites `test_later`, which does not exist"]


def test_a_pending_row_still_names_unambiguous_evidence(tmp_path: Path) -> None:
    root = _repo(tmp_path, "| `desk` | r | pending: `test_later` and `test_replay` |\n")
    _ = (root / "tests" / "test_b.py").write_text("def test_replay() -> None: ...\n")
    problems = spec_evidence.check(root)
    assert any("defined 2 times" in line for line in problems), problems


def test_evidence_cells_read_only_names_and_paths(tmp_path: Path) -> None:
    rows = "| `range` | r | property `test_replay` up to `2^64 - 1` |\n| `x` | r | `a + b` |\n"
    assert spec_evidence.check(_repo(tmp_path, rows)) == ["specs/a.md: row `x` names no evidence"]


def test_a_missing_path_is_read_from_the_repository_root(tmp_path: Path) -> None:
    rows = "| `corpus` | r | `test_replay` over `v2/` |\n"
    assert spec_evidence.check(_repo(tmp_path, rows)) == [
        (
            "specs/a.md: row `corpus` cites `v2/`, which does not exist (paths start at the"
            " repository root)"
        )
    ]


def test_a_draft_spec_with_an_event_corpus_fails_replay_check(tmp_path: Path) -> None:
    (tmp_path / "specs").mkdir()
    _ = (tmp_path / "specs" / "a.md").write_text("- **Status:** draft\n")
    (tmp_path / "contracts" / "events" / "a" / "v1").mkdir(parents=True)
    _, problems = gate.replay_check_paths(tmp_path)
    assert problems[0].startswith("specs/a.md is a draft but `contracts/events/a/` holds a corpus")


@pytest.mark.parametrize("name", ["desk.scenario.pending", "notes.md"])
def test_replay_check_skips_a_pending_scenario(tmp_path: Path, name: str) -> None:
    (tmp_path / "specs").mkdir()
    _ = (tmp_path / "specs" / "a.md").write_text("- **Status:** approved\n")
    (tmp_path / "contracts" / "a").mkdir(parents=True)
    _ = (tmp_path / "contracts" / "a" / "basic.scenario").write_text("")
    _ = (tmp_path / "contracts" / "a" / name).write_text("")
    assert gate.replay_check_paths(tmp_path) == (["contracts/a/basic.scenario"], [])

"""spec-ears: every `R<n>` row is one EARS sentence, and no spec hides open questions."""

from pathlib import Path

import pytest

from tools import spec_ears

ROOT = Path(__file__).resolve().parents[2]
"""The repository root."""

MARKER = "[NEEDS CLARIFICATION: which currency?]"
"""One open question, as a spec writes it."""

NOT_EARS = (
    "is not one EARS sentence; write it as `WHEN <trigger> THE SYSTEM SHALL <response>`"
    " (or the ubiquitous, WHILE, IF … THEN or WHERE form)"
)
"""The problem a row that matches no EARS form gets."""


def _spec(status: str, rows: list[str], extra: list[str] | None = None) -> str:
    """A spec package with one status, the given requirement rows and any extra lines."""
    head = ["# Spec package: x", "", f"- **Status:** {status}", ""]
    table = ["| Id | Requirement (EARS) | Evidence |", "|---|---|---|", *rows, ""]
    return "\n".join([*head, *table, *(extra or [])])


def _repo(root: Path, files: dict[str, str]) -> Path:
    """A scratch repository whose `specs/` folder holds `files` (name to text)."""
    (root / "specs").mkdir()
    for name, text in files.items():
        _ = (root / "specs" / name).write_text(text)
    return root


def test_only_rows_whose_first_cell_is_r_n_are_requirement_rows() -> None:
    text = "\n".join(
        [
            "| Id | Requirement (EARS) | Evidence |",
            "|---|---|---|",
            "| `R1` | THE SYSTEM SHALL keep a log | `t` |",
            "| R12 | WHEN asked THE SYSTEM SHALL answer | `t` |",
            "| `replay-matches` | replay reproduces state | `t` |",
            "| Rx | not an id | `t` |",
        ]
    )
    assert spec_ears.requirement_rows(text) == [
        ("R1", "THE SYSTEM SHALL keep a log"),
        ("R12", "WHEN asked THE SYSTEM SHALL answer"),
    ]


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("THE SYSTEM SHALL store every accepted event", id="ubiquitous"),
        pytest.param("WHEN a deposit is accepted THE SYSTEM SHALL raise the balance", id="event"),
        pytest.param("WHEN a deposit is accepted, THE SYSTEM SHALL raise it by N", id="comma"),
        pytest.param("WHILE the account is closed THE SYSTEM SHALL reject commands", id="state"),
        pytest.param("IF N is 0 THEN THE SYSTEM SHALL reject it with `zero-amount`", id="unwanted"),
        pytest.param("WHERE a database is configured THE SYSTEM SHALL use it", id="optional"),
        pytest.param("WHILE open, WHEN close arrives THE SYSTEM SHALL close it", id="state+event"),
        pytest.param("WHEN a command arrives THE STORE SHALL NOT record a rejection", id="named"),
    ],
)
def test_a_valid_ears_row_passes(text: str) -> None:
    assert spec_ears.requirement_problems(text) == []


def test_a_row_that_is_not_an_ears_sentence_fails_with_the_forms_to_use() -> None:
    assert spec_ears.requirement_problems("Deposits raise the balance") == [NOT_EARS]


def test_a_trigger_that_lists_things_with_commas_fails_and_names_the_comma() -> None:
    text = "IF a door number, booking id or length is invalid THEN THE SYSTEM SHALL reject it"
    assert spec_ears.requirement_problems(text) == [
        (
            "is not one EARS sentence; a comma ends the WHEN, IF, WHILE or WHERE clause, so join"
            " a list inside one with `or` or `and`"
        )
    ]


def test_a_row_with_two_shall_clauses_fails_and_asks_for_a_split() -> None:
    text = "WHEN close arrives THE SYSTEM SHALL ask and THE SYSTEM SHALL wait"
    assert spec_ears.requirement_problems(text) == [
        "has 2 SHALL clauses; split it into one row per SHALL"
    ]


@pytest.mark.parametrize(
    ("word", "text"),
    [
        ("fast", "WHEN asked THE SYSTEM SHALL answer fast"),
        ("should", "WHEN asked THE SYSTEM SHALL answer as it should"),
        ("etc", "WHEN asked THE SYSTEM SHALL log the time, user etc. for audit"),
        ("and/or", "WHEN asked THE SYSTEM SHALL log and/or print it"),
        ("User-Friendly", "THE SYSTEM SHALL show a User-Friendly message"),
    ],
)
def test_a_row_with_a_weak_word_fails(word: str, text: str) -> None:
    assert spec_ears.requirement_problems(text) == [
        f'uses the weak word "{word}"; give a number or a checkable rule, or drop it'
    ]


def test_a_weak_word_must_be_a_whole_word() -> None:
    assert spec_ears.requirement_problems("THE SYSTEM SHALL keep breakfast orders") == []


def test_problems_name_the_file_and_the_row_id(tmp_path: Path) -> None:
    root = _repo(tmp_path, {"x.md": _spec("draft", ["| `R3` | Deposits are fast | `t` |"])})
    assert spec_ears.check(root) == [
        f"specs/x.md: row `R3` {NOT_EARS}",
        (
            'specs/x.md: row `R3` uses the weak word "fast"; give a number or a checkable rule, or'
            " drop it"
        ),
    ]


def test_a_pending_row_of_an_approved_spec_is_checked_too(tmp_path: Path) -> None:
    row = "| `R4` | Closing is quick | pending: property `test_close` |"
    root = _repo(tmp_path, {"x.md": _spec("approved", [row])})
    assert spec_ears.check(root) == [f"specs/x.md: row `R4` {NOT_EARS}"]


def test_an_approved_spec_with_an_open_question_fails_and_a_draft_with_three_passes(
    tmp_path: Path,
) -> None:
    root = _repo(
        tmp_path,
        {
            "approved.md": _spec("approved", [], [MARKER]),
            "draft.md": _spec("draft", [], [MARKER, MARKER, MARKER]),
        },
    )
    assert spec_ears.check(root) == [
        (
            "specs/approved.md: `Status: approved` with 1 `[NEEDS CLARIFICATION` marker; resolve"
            " each into a requirement, a non-goal or an assumption, or set `Status: draft`"
        )
    ]


def test_any_spec_with_more_than_three_open_questions_fails(tmp_path: Path) -> None:
    root = _repo(tmp_path, {"x.md": _spec("draft", [], [MARKER] * 4)})
    assert spec_ears.check(root) == [
        (
            "specs/x.md: 4 `[NEEDS CLARIFICATION` markers (at most 3); resolve the rest into"
            " requirements, non-goals or assumptions"
        )
    ]


def test_a_marker_inside_an_html_comment_does_not_count(tmp_path: Path) -> None:
    comment = "<!-- At most three, each written as [NEEDS CLARIFICATION: <question>]. -->"
    assert spec_ears.check(_repo(tmp_path, {"x.md": _spec("approved", [], [comment])})) == []


def test_the_readme_and_files_starting_with_an_underscore_are_not_checked(tmp_path: Path) -> None:
    bad = _spec("approved", ["| `R1` | vague | `t` |"], [MARKER])
    assert spec_ears.check(_repo(tmp_path, {"README.md": bad, "_template.md": bad})) == []


def test_every_requirement_row_in_this_repository_is_ears() -> None:
    assert spec_ears.check(ROOT) == []

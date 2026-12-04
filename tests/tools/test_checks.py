"""The gate's own checks: each rule fires on a bad example and stays quiet on a good one."""

from pathlib import Path

import pytest

from tools import gate, spec_evidence, tidy

ROOT = Path(__file__).resolve().parents[2]
"""The repository root."""

MARK = "TO" + "DO"
"""Split so the to-do rule does not fire on this file."""


@pytest.mark.parametrize(
    ("source", "problem"),
    [
        pytest.param("# x = compute(y)\n", "commented-out code", id="commented-out assignment"),
        pytest.param("# if ready:\n#     go()\n", "commented-out code", id="commented-out block"),
        pytest.param("x = 1  # noqa: E501\n", "suppression without a reason", id="bare noqa"),
        pytest.param("# ruff: noqa\n", "file-level checker switch", id="file-level noqa"),
        pytest.param("# pyright: basic\n", "file-level checker switch", id="pyright mode"),
        pytest.param(f"# {MARK}: later\n", "to-do marker without an issue", id="to-do"),
        pytest.param("# Added a cache here.\n", "change history", id="history comment"),
        pytest.param("LIMIT = 3\n", "constant without a docstring", id="bare constant"),
    ],
)
def test_tidy_rejects(source: str, problem: str) -> None:
    problems = tidy.check_text("example.py", source)
    assert any(problem in line for line in problems), problems


@pytest.mark.parametrize(
    "source",
    [
        pytest.param("# The store is append-only, so a retry can't reorder events.\n", id="prose"),
        pytest.param("# fallthrough\n", id="single word"),
        pytest.param("x = 1  # noqa: E501 -- a URL that can't be split\n", id="noqa with reason"),
        pytest.param(f"# {MARK}(#12): drop once the store is persistent\n", id="to-do with issue"),
        pytest.param('LIMIT = 3\n"""Why three."""\n', id="documented constant"),
        pytest.param('"""# x = 1 is only text in a docstring."""\n', id="docstring"),
    ],
)
def test_tidy_accepts(source: str) -> None:
    assert tidy.check_text("example.py", source) == []


@pytest.mark.parametrize(
    ("shown", "source", "problem"),
    [
        pytest.param("tests/a.py", "assert True\n", "always true", id="assert True"),
        pytest.param("tests/a.py", "assert 1, 'x'\n", "always true", id="assert constant"),
        pytest.param("tests/a.py", "assert x == x\n", "always true", id="same both sides"),
        pytest.param("tests/a.py", "assert f(y) is f(y)\n", "always true", id="same call"),
        pytest.param("tests/a.py", "assert (a, b)\n", "always true", id="non-empty tuple"),
        pytest.param(
            "tests/core/a.py", "from unittest import mock\n", "mock in a core test", id="mock"
        ),
        pytest.param(
            "tests/core/a.py", "import unittest.mock\n", "mock in a core test", id="import mock"
        ),
        pytest.param(
            "tests/core/a.py", "def test_x(mocker): ...\n", "mock in a core test", id="mocker"
        ),
    ],
)
def test_tidy_rejects_weak_tests(shown: str, source: str, problem: str) -> None:
    problems = tidy.check_text(shown, source)
    assert any(problem in line for line in problems), problems


@pytest.mark.parametrize(
    ("shown", "source"),
    [
        pytest.param("tests/a.py", "assert x == y\n", id="two sides"),
        pytest.param("tests/a.py", "assert not x\n", id="negation"),
        pytest.param("tests/a.py", "assert x < x + 1\n", id="different expressions"),
        pytest.param("tests/a.py", "assert False, 'unreachable'\n", id="assert False"),
        pytest.param("tests/shell/a.py", "from unittest import mock\n", id="mock at the shell"),
        pytest.param("src/a.py", "assert x == x\n", id="outside tests"),
    ],
)
def test_tidy_accepts_real_checks(shown: str, source: str) -> None:
    assert tidy.check_text(shown, source) == []


def test_the_repository_is_tidy() -> None:
    assert tidy.check(ROOT) == []


def test_spec_rows_are_read_from_the_evidence_column() -> None:
    table = "| Id | Invariant | Evidence |\n|---|---|---|\n| `a` | x | test `t` and `b/c.md` |\n"
    assert spec_evidence.evidence_rows(table) == [("a", "test `t` and `b/c.md`")]


def test_every_spec_cites_evidence_that_exists() -> None:
    assert spec_evidence.check(ROOT) == []


def test_changed_files_map_to_mutant_globs() -> None:
    assert gate.module_pattern(Path("src/ledger/core/money.py")) == "ledger.core.money.*"
    assert gate.module_pattern(Path("src/ledger/shell/__init__.py")) == "ledger.shell.*"
    assert gate.is_unkilled(
        "    ledger.core.money.x_f__mutmut_1: survived", ["ledger.core.money.*"]
    )
    assert not gate.is_unkilled("    ledger.cli.x_f__mutmut_1: survived", ["ledger.core.money.*"])
    assert not gate.is_unkilled(
        "    ledger.core.money.x_f__mutmut_2: killed", ["ledger.core.money.*"]
    )

"""The documented error codes are exactly the core's: a new code can't ship without a docs row."""

import re
import typing
from pathlib import Path

from ledger.core import DomainError

OPERATIONS = Path(__file__).parents[2] / "docs" / "operations.md"
"""The page with the error-code tables."""

REJECTION_TABLE = "Rejection codes, from the core"
"""The sentence that introduces the table of the core's codes."""


def documented_rejection_codes(text: str) -> set[str]:
    """The backticked codes in the first column of the table after `REJECTION_TABLE`."""
    table = text[text.index(REJECTION_TABLE) :].split("\n\n")[1]
    return set(re.findall(r"^\| `([a-z-]+)` \|", table, flags=re.MULTILINE))


def core_codes() -> set[str]:
    """The `code` of every variant of the core's `DomainError` union."""
    variants = typing.cast("tuple[type[DomainError], ...]", typing.get_args(DomainError))
    return {variant.code for variant in variants}


def test_the_documented_rejection_codes_are_the_core_codes() -> None:
    assert core_codes()
    assert documented_rejection_codes(OPERATIONS.read_text()) == core_codes()


def test_the_table_reader_finds_only_that_table() -> None:
    text = f"{REJECTION_TABLE}:\n\n| Code | x |\n|---|---|\n| `a-b` | y |\n\n| `other` | z |\n"
    assert documented_rejection_codes(text) == {"a-b"}

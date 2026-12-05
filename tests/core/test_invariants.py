"""The invariant predicates `replay-check` shares with the property tests catch what they claim."""

import re
from pathlib import Path

import pytest

from ledger.core import (
    Account,
    AccountClosed,
    AccountOpened,
    AccountSummary,
    Amount,
    CommandId,
    Deposited,
    Event,
    Open,
    Withdrew,
    violated_invariants,
)
from ledger.core.invariants import (
    CHECKS,
    REPLAY_MATCHES,
    conserves_value,
    nothing_follows_a_close,
    stored_summary_agrees,
    summary_matches_account,
)

SPEC = Path(__file__).parents[2] / "specs" / "ledger.md"
"""The spec whose invariant ids the checks report."""

OPENED = AccountOpened(CommandId(1))
"""The first event of every history below."""

HISTORY: tuple[Event, ...] = (
    OPENED,
    Deposited(CommandId(2), Amount(10)),
    Withdrew(CommandId(3), Amount(4)),
)
"""A valid history: balance 6."""

AFTER = Account(Open(Amount(6)), frozenset({CommandId(1), CommandId(2), CommandId(3)}))
"""The account `HISTORY` replays to."""


def spec_invariant_ids() -> set[str]:
    """The ids in the first column of the spec's invariant table."""
    return set(re.findall(r"^\| `([a-z-]+)` \|", SPEC.read_text(), flags=re.MULTILINE))


def test_every_reported_id_is_a_spec_invariant() -> None:
    reported = {REPLAY_MATCHES, *(name for name, _ in CHECKS)}
    assert reported <= spec_invariant_ids()
    assert len(CHECKS) == len({name for name, _ in CHECKS})


def test_a_valid_history_breaks_nothing() -> None:
    assert violated_invariants(HISTORY) == ()
    assert violated_invariants(()) == ()
    assert violated_invariants(HISTORY, AccountSummary(3, 10, 4, closed=False)) == ()


def test_a_history_that_does_not_replay_reports_replay_matches() -> None:
    assert violated_invariants((OPENED, OPENED)) == ("replay-matches",)


def test_a_stored_summary_that_disagrees_is_reported() -> None:
    wrong = AccountSummary(3, 10, 5, closed=False)
    assert violated_invariants(HISTORY, wrong) == ("projection-matches-replay",)


@pytest.mark.parametrize(
    "stored",
    [
        pytest.param(AccountSummary(), id="nothing folded yet"),
        pytest.param(AccountSummary(2, 10, 0, closed=False), id="lagging two events"),
        pytest.param(AccountSummary(3, 10, 4, closed=False), id="caught up"),
    ],
)
def test_a_lagging_summary_agrees(stored: AccountSummary) -> None:
    assert stored_summary_agrees(stored, HISTORY)


@pytest.mark.parametrize(
    "stored",
    [
        pytest.param(AccountSummary(4, 10, 4, closed=False), id="ahead of the log"),
        pytest.param(AccountSummary(-1, 0, 0, closed=False), id="negative position"),
        pytest.param(AccountSummary(2, 9, 0, closed=False), id="wrong total"),
        pytest.param(AccountSummary(1, 0, 0, closed=True), id="closed too early"),
    ],
)
def test_a_wrong_summary_disagrees(stored: AccountSummary) -> None:
    assert not stored_summary_agrees(stored, HISTORY)


def test_conservation_catches_a_wrong_balance() -> None:
    assert conserves_value(AFTER, HISTORY)
    assert not conserves_value(Account(Open(Amount(7))), HISTORY)
    overdrawn = (OPENED, Withdrew(CommandId(2), Amount(1)))
    assert not conserves_value(Account(Open(Amount(0))), overdrawn)


def test_closed_is_final_catches_an_event_after_close() -> None:
    assert nothing_follows_a_close((OPENED, AccountClosed(CommandId(2))))
    assert not nothing_follows_a_close((OPENED, AccountClosed(CommandId(2)), OPENED))


def test_the_projection_check_catches_each_field() -> None:
    assert summary_matches_account(AccountSummary(3, 10, 4, closed=False), AFTER, HISTORY)
    assert not summary_matches_account(AccountSummary(2, 10, 4, closed=False), AFTER, HISTORY)
    assert not summary_matches_account(AccountSummary(3, 11, 4, closed=False), AFTER, HISTORY)
    assert not summary_matches_account(AccountSummary(3, 10, 4, closed=True), AFTER, HISTORY)


def test_each_check_in_the_table_can_fail() -> None:
    checks = dict(CHECKS)
    assert not checks["conservation"](Account(Open(Amount(1))), HISTORY, None)
    assert not checks["closed-is-final"](AFTER, (AccountClosed(CommandId(9)), OPENED), None)
    wrong = AccountSummary(1, 0, 0, closed=True)
    assert not checks["projection-matches-replay"](AFTER, HISTORY, wrong)
    assert checks["projection-matches-replay"](AFTER, HISTORY, None)

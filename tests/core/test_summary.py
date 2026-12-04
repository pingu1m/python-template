"""The account summary read model: it agrees with replay, and catching up is safe to repeat."""

from hypothesis import given
from hypothesis import strategies as st

from ledger.core import (
    AccountSummary,
    Closed,
    Command,
    catch_up,
)
from tests.strategies import histories, run


@given(histories())
def test_the_summary_matches_the_replayed_account(commands: list[Command]) -> None:
    account, log = run(commands)
    summary = catch_up(AccountSummary(), tuple(log))
    assert summary.position == len(log)
    assert summary.deposited - summary.withdrawn == account.balance().minor_units
    assert summary.closed == isinstance(account.status, Closed)


@given(histories(), st.data())
def test_resuming_from_any_position_gives_the_same_summary(
    commands: list[Command], data: st.DataObject
) -> None:
    _, log = run(commands)
    events = tuple(log)
    stopped_at = data.draw(st.integers(0, len(events)))
    resumed = catch_up(catch_up(AccountSummary(), events[:stopped_at]), events)
    assert resumed == catch_up(AccountSummary(), events)


@given(histories())
def test_catching_up_again_changes_nothing(commands: list[Command]) -> None:
    _, log = run(commands)
    events = tuple(log)
    once = catch_up(AccountSummary(), events)
    assert catch_up(once, events) == once

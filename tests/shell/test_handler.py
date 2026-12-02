"""The shell: the in-memory store's concurrency check and `handle` end to end."""

from ledger.core import (
    AccountOpened,
    Amount,
    Command,
    CommandId,
    Event,
    InsufficientFunds,
    OpenAccount,
    UnexpectedEvent,
    Withdraw,
    Withdrew,
)
from ledger.shell import Conflict, InMemoryEventStore, handle


def test_a_rejected_command_appends_nothing() -> None:
    store = InMemoryEventStore()
    assert handle(store, Command(CommandId(1), OpenAccount())) == (AccountOpened(CommandId(1)),)
    result = handle(store, Command(CommandId(2), Withdraw(Amount(1))))
    assert result == InsufficientFunds(balance=Amount(0), requested=Amount(1))
    assert len(store.load()) == 1


def test_a_stale_append_is_a_conflict() -> None:
    store = InMemoryEventStore()
    _ = handle(store, Command(CommandId(1), OpenAccount()))
    assert store.append(0, ()) == Conflict(expected=0, actual=1)


def test_a_corrupt_history_is_reported_not_decided() -> None:
    bad = Withdrew(CommandId(2), Amount(1))
    store = InMemoryEventStore([AccountOpened(CommandId(1)), bad])
    assert handle(store, Command(CommandId(3), OpenAccount())) == UnexpectedEvent(bad)


class AlwaysConflicts:
    """A store where another writer always got there first."""

    def load(self) -> tuple[Event, ...]:
        return ()

    def append(self, expected_len: int, events: tuple[Event, ...]) -> Conflict | None:
        del events
        return Conflict(expected=expected_len, actual=expected_len + 1)


def test_a_lost_race_is_reported_as_a_conflict() -> None:
    assert handle(AlwaysConflicts(), Command(CommandId(1), OpenAccount())) == Conflict(0, 1)

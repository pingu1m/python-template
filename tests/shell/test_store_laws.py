"""The store laws, run against every `EventStore`: in memory in the gate, PostgreSQL in CI.

Each test gets two handles on one fresh stream, as two writers would have. For the in-memory store
they are the same object; for PostgreSQL they are two connections. Two writers that both loaded
the same length race here one after the other; `test_pg_store.py` holds one PostgreSQL transaction
open to make the insert itself collide, and the simulation interleaves whole clients.
"""

from collections.abc import Generator
from typing import cast

import psycopg
import pytest

from ledger.core import AccountOpened, Amount, CommandId, Deposited, Event, Withdrew
from ledger.shell import Conflict, EventStore, InMemoryEventStore
from ledger.shell.pg_store import PgEventStore

type Writers = tuple[EventStore, EventStore]
"""Two handles on the same stream."""

OPEN_AND_DEPOSIT: tuple[Event, ...] = (
    AccountOpened(CommandId(1)),
    Deposited(CommandId(2), Amount(2**64 - 1)),
)
"""Two events, one with the largest amount, which a store must keep exactly."""


@pytest.fixture(params=["memory", "postgres"])
def writers(request: pytest.FixtureRequest) -> Generator[Writers]:
    """Two writers on one new stream of the store named by the parameter."""
    if cast("str", request.param) == "memory":
        store = InMemoryEventStore()
        yield store, store
        return
    url = cast("str", request.getfixturevalue("database_url"))
    with (
        psycopg.connect(url, autocommit=True) as first,
        psycopg.connect(url, autocommit=True) as second,
    ):
        yield PgEventStore(first, "account-1"), PgEventStore(second, "account-1")


def test_append_then_load_returns_the_events_in_order(writers: Writers) -> None:
    store, _ = writers
    assert store.append(0, OPEN_AND_DEPOSIT) is None
    withdrawal = (Withdrew(CommandId(3), Amount(1)),)
    assert store.append(2, withdrawal) is None
    assert store.load() == (*OPEN_AND_DEPOSIT, *withdrawal)


def test_a_new_stream_is_empty(writers: Writers) -> None:
    store, _ = writers
    assert store.load() == ()
    assert store.append(0, ()) is None
    assert store.load() == ()


def test_a_stale_expected_length_conflicts_and_writes_nothing(writers: Writers) -> None:
    store, other = writers
    assert store.append(0, OPEN_AND_DEPOSIT) is None
    late = (Withdrew(CommandId(3), Amount(1)),)
    assert other.append(1, late) == Conflict(expected=1, actual=2)
    assert other.append(0, ()) == Conflict(expected=0, actual=2)
    assert store.load() == OPEN_AND_DEPOSIT


def test_an_expected_length_past_the_end_conflicts(writers: Writers) -> None:
    store, _ = writers
    assert store.append(3, OPEN_AND_DEPOSIT) == Conflict(expected=3, actual=0)
    assert store.load() == ()


def test_two_writers_at_the_same_length_one_wins(writers: Writers) -> None:
    first, second = writers
    assert first.load() == second.load() == ()
    assert first.append(0, (AccountOpened(CommandId(1)),)) is None
    assert second.append(0, (AccountOpened(CommandId(2)),)) == Conflict(expected=0, actual=1)
    assert second.load() == (AccountOpened(CommandId(1)),)

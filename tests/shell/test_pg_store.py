"""PostgreSQL specifics of the event store and the summary projection.

The unique index as the last line of defence, unreadable rows, and the projection's read rule and
checkpoint. These run only where a database is configured (`tests/postgres.py`).
"""

import threading
import time
from typing import Final

import psycopg
import pytest

from ledger.core import (
    AccountClosed,
    AccountOpened,
    AccountSummary,
    Amount,
    CommandId,
    Deposited,
    Event,
    UnreadableEvent,
    Withdrew,
)
from ledger.shell import Conflict
from ledger.shell.pg_store import (
    PgEventStore,
    StoredEventUnreadableError,
    catch_up_summaries,
    load_summary,
    stream_ids,
)

type Connection = psycopg.Connection[tuple[object, ...]]
"""An autocommit connection to the test schema."""

WAIT_SECONDS: Final = 10.0
"""How long a test waits for another connection to block or finish before failing."""

OPENED: Final = AccountOpened(CommandId(1))
"""The first event of every stream below."""

INSERT_RAW: Final = """
    INSERT INTO events (stream_id, stream_version, event_type, event_version, payload)
    VALUES (%s, %s, %s, %s, %s::jsonb)
"""
"""Writes a row the way another program might, bypassing `PgEventStore`."""


def wait_until_blocked(connection: Connection) -> None:
    """Return once some other backend is waiting on a lock; fail after `WAIT_SECONDS`."""
    deadline = time.monotonic() + WAIT_SECONDS
    while time.monotonic() < deadline:
        row = connection.execute(
            "SELECT count(*) FROM pg_stat_activity WHERE wait_event_type = 'Lock'"
        ).fetchone()
        if row is not None and row[0] == 1:
            return
        time.sleep(0.01)
    pytest.fail("the second writer never blocked on the first one's insert")


def test_a_colliding_insert_is_a_conflict(database_url: str, connection: Connection) -> None:
    with psycopg.connect(database_url) as racing:
        _ = racing.execute(INSERT_RAW, ("account-1", 1, "AccountOpened", 1, '{"at": 7}'))
        results: list[Conflict | None] = []
        store = PgEventStore(connection, "account-1")
        writer = threading.Thread(target=lambda: results.append(store.append(0, (OPENED,))))
        writer.start()
        with psycopg.connect(database_url, autocommit=True) as watcher:
            wait_until_blocked(watcher)
        racing.commit()
        writer.join(timeout=WAIT_SECONDS)
    assert results == [Conflict(expected=0, actual=1)]
    assert store.load() == (AccountOpened(CommandId(7)),)


def test_a_row_the_core_cannot_read_raises(connection: Connection) -> None:
    _ = connection.execute(INSERT_RAW, ("account-1", 1, "AccountOpened", 9, '{"at": 1}'))
    with pytest.raises(StoredEventUnreadableError) as raised:
        _ = PgEventStore(connection, "account-1").load()
    assert raised.value.unreadable == UnreadableEvent("AccountOpened", 9)
    assert str(raised.value) == "stream 'account-1': cannot read AccountOpened version 9"


def test_streams_are_kept_apart_and_listed(connection: Connection) -> None:
    assert stream_ids(connection) == []
    assert PgEventStore(connection, "b").append(0, (OPENED,)) is None
    assert PgEventStore(connection, "a").append(0, (OPENED,)) is None
    assert stream_ids(connection) == ["a", "b"]
    assert PgEventStore(connection, "a").load() == (OPENED,)


def history(*amounts: int) -> tuple[Event, ...]:
    """Open, then deposit each amount with increasing command ids."""
    return (OPENED, *(Deposited(CommandId(i), Amount(n)) for i, n in enumerate(amounts, 2)))


def test_the_projection_folds_each_event_once(connection: Connection) -> None:
    store = PgEventStore(connection, "account-1")
    assert load_summary(connection, "account-1") is None
    assert catch_up_summaries(connection) == 0
    assert store.append(0, history(5, 2**64 - 1)) is None
    assert catch_up_summaries(connection) == 3
    assert catch_up_summaries(connection) == 0
    closing = (Withdrew(CommandId(9), Amount(5)), AccountClosed(CommandId(10)))
    assert store.append(3, closing) is None
    assert catch_up_summaries(connection) == 2
    summary = AccountSummary(5, 5 + 2**64 - 1, 5, closed=True)
    assert load_summary(connection, "account-1") == summary
    assert checkpoint(connection) == (5, True)


def checkpoint(connection: Connection) -> tuple[object, ...] | None:
    """The summary checkpoint's position, and whether its transaction is the last event's."""
    return connection.execute("""
        SELECT last_position, last_transaction_id::text = (
            SELECT transaction_id::text FROM events ORDER BY global_position DESC LIMIT 1
        )
        FROM projection_checkpoints WHERE name = 'account_summaries'
    """).fetchone()


def test_the_projection_never_skips_an_event_that_commits_late(
    database_url: str, connection: Connection
) -> None:
    with psycopg.connect(database_url) as slow:
        _ = slow.execute("SELECT 1")
        assert PgEventStore(slow, "slow").append(0, history(1)) is None
        assert PgEventStore(connection, "fast").append(0, history(2)) is None
        assert catch_up_summaries(connection) == 0
        slow.commit()
    assert catch_up_summaries(connection) == 4
    assert load_summary(connection, "slow") == AccountSummary(2, 1, 0, closed=False)
    assert load_summary(connection, "fast") == AccountSummary(2, 2, 0, closed=False)


def test_a_rebuilt_projection_skips_what_a_summary_already_holds(connection: Connection) -> None:
    store = PgEventStore(connection, "account-1")
    assert store.append(0, history(3, 4)) is None
    assert catch_up_summaries(connection) == 3
    _ = connection.execute(
        "UPDATE projection_checkpoints SET last_transaction_id = '0', last_position = 0"
    )
    assert catch_up_summaries(connection) == 0
    assert load_summary(connection, "account-1") == AccountSummary(3, 7, 0, closed=False)


def test_a_catch_up_waits_for_the_one_already_running(
    database_url: str, connection: Connection
) -> None:
    with psycopg.connect(database_url) as running:
        _ = running.execute("SELECT 1 FROM projection_checkpoints FOR UPDATE")
        _ = connection.execute("SET lock_timeout = '50ms'")
        with pytest.raises(psycopg.errors.LockNotAvailable):
            _ = catch_up_summaries(connection)


def test_a_catch_up_names_the_stream_it_cannot_read(connection: Connection) -> None:
    _ = connection.execute(INSERT_RAW, ("account-1", 1, "AccountOpened", 9, '{"at": 1}'))
    with pytest.raises(StoredEventUnreadableError) as raised:
        _ = catch_up_summaries(connection)
    assert str(raised.value) == "stream 'account-1': cannot read AccountOpened version 9"

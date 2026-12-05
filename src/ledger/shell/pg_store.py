"""The PostgreSQL event store and the account summary projection, with psycopg 3.

The schema is `migrations/0001_events.sql`. One `PgEventStore` is one account's stream, so it
implements the same `EventStore` Protocol as `InMemoryEventStore` and passes the same store-law
tests (`tests/shell/test_store_laws.py`).

- Appending checks the stream's length and inserts `stream_version = expected + i` in one
  transaction. A concurrent writer that inserts the same version first makes the insert fail with
  a unique violation, which is the same `Conflict` the in-memory store returns.
- Every stored event carries its `event_version` and is read back through `ledger.core.upcast`.
- `catch_up_summaries` folds new events into `account_summaries` and moves the projection's
  checkpoint in the same transaction. It reads in `(transaction_id, global_position)` order and
  only rows older than every transaction still running, so an event that commits late is never
  skipped (docs/persistence.md#the-read-rule-xid8-not-the-position).
"""

from dataclasses import dataclass
from typing import Final, final

import psycopg
from psycopg.rows import class_row
from psycopg.types.json import Jsonb

from ledger.core import (
    AccountSummary,
    Event,
    StoredEvent,
    UnreadableEvent,
    encode,
    project,
    upcast,
)
from ledger.shell.store import Conflict

SUMMARY_PROJECTION: Final = "account_summaries"
"""The checkpoint row of the account summary projection, named after its table."""


class StoredEventUnreadableError(ValueError):
    """A stored event this version of the core cannot read; the stream needs an upcaster."""

    def __init__(self, stream_id: str, unreadable: UnreadableEvent) -> None:
        where = f"{unreadable.event_type} version {unreadable.event_version}"
        super().__init__(f"stream {stream_id!r}: cannot read {where}")
        self.unreadable: UnreadableEvent = unreadable


@final
@dataclass(frozen=True, slots=True)
class _EventRow:
    event_type: str
    event_version: int
    payload: dict[str, object]


@final
@dataclass(frozen=True, slots=True)
class _Count:
    count: int


@final
@dataclass(frozen=True, slots=True)
class _NewEventRow:
    transaction_id: str
    global_position: int
    stream_id: str
    stream_version: int
    event_type: str
    event_version: int
    payload: dict[str, object]


@final
@dataclass(frozen=True, slots=True)
class _SummaryRow:
    position: int
    deposited: str
    withdrawn: str
    closed: bool


@final
@dataclass(frozen=True, slots=True)
class _StreamRow:
    stream_id: str


def read_event(stream_id: str, row: _EventRow | _NewEventRow) -> Event:
    """Upcast one stored row into a domain event, or raise if this core can't read it."""
    event = upcast(StoredEvent(row.event_type, row.event_version, row.payload))
    if isinstance(event, UnreadableEvent):
        raise StoredEventUnreadableError(stream_id, event)
    return event


@final
class PgEventStore:
    """One account's event stream in PostgreSQL; see `ledger.shell.EventStore`."""

    def __init__(self, connection: psycopg.Connection[tuple[object, ...]], stream_id: str) -> None:
        self.connection: psycopg.Connection[tuple[object, ...]] = connection
        self.stream_id: str = stream_id

    def load(self) -> tuple[Event, ...]:
        """Return the whole history, oldest event first.

        Raises:
            StoredEventUnreadableError: when a stored event has a type or version the core
                does not know.
        """
        with self.connection.cursor(row_factory=class_row(_EventRow)) as cursor:
            rows = cursor.execute(
                """
                SELECT event_type, event_version, payload FROM events
                WHERE stream_id = %s ORDER BY stream_version
                """,
                (self.stream_id,),
            ).fetchall()
        return tuple(read_event(self.stream_id, row) for row in rows)

    def append(self, expected_len: int, events: tuple[Event, ...]) -> Conflict | None:
        """Append `events` if nobody else appended since `expected_len`; see `EventStore`."""
        try:
            with self.connection.transaction():
                actual = self._length()
                if actual != expected_len:
                    return Conflict(expected=expected_len, actual=actual)
                self._insert(expected_len, events)
        except psycopg.errors.UniqueViolation:
            return Conflict(expected=expected_len, actual=self._length())
        return None

    def _length(self) -> int:
        with self.connection.cursor(row_factory=class_row(_Count)) as cursor:
            query = """
                SELECT count(*) AS count FROM events WHERE stream_id = %s
            """
            [row] = cursor.execute(query, (self.stream_id,)).fetchall()
        return row.count

    def _insert(self, expected_len: int, events: tuple[Event, ...]) -> None:
        stored = [encode(event) for event in events]
        with self.connection.cursor() as cursor:
            cursor.executemany(
                """
                INSERT INTO events (stream_id, stream_version, event_type, event_version, payload)
                VALUES (%s, %s, %s, %s, %s)
                """,
                [
                    (self.stream_id, version, e.event_type, e.event_version, Jsonb(e.payload))
                    for version, e in enumerate(stored, expected_len + 1)
                ],
            )


def stream_ids(connection: psycopg.Connection[tuple[object, ...]]) -> list[str]:
    """Every stream that has at least one event, in name order."""
    with connection.cursor(row_factory=class_row(_StreamRow)) as cursor:
        rows = cursor.execute("""
            SELECT DISTINCT stream_id FROM events ORDER BY stream_id
        """).fetchall()
    return [row.stream_id for row in rows]


def load_summary(
    connection: psycopg.Connection[tuple[object, ...]], stream_id: str
) -> AccountSummary | None:
    """The stored summary of one stream, or None when the projection has not reached it yet."""
    with connection.cursor(row_factory=class_row(_SummaryRow)) as cursor:
        row = cursor.execute(
            """
            SELECT position, deposited::text AS deposited, withdrawn::text AS withdrawn, closed
            FROM account_summaries WHERE stream_id = %s
            """,
            (stream_id,),
        ).fetchone()
    if row is None:
        return None
    return AccountSummary(row.position, int(row.deposited), int(row.withdrawn), row.closed)


def catch_up_summaries(connection: psycopg.Connection[tuple[object, ...]]) -> int:
    """Fold every event committed since the checkpoint into `account_summaries`.

    The summaries and the checkpoint change in one transaction, and an event at or below a
    summary's position is skipped, so running this twice, or after a crash, counts nothing twice.
    Returns how many events were folded.
    """
    with connection.transaction():
        _ = connection.execute(
            """
            SELECT 1 FROM projection_checkpoints WHERE name = %s FOR UPDATE
            """,
            (SUMMARY_PROJECTION,),
        )
        rows = _events_after_checkpoint(connection)
        summaries: dict[str, AccountSummary] = {}
        folded = 0
        for row in rows:
            known = summaries.get(row.stream_id) or load_summary(connection, row.stream_id)
            summary = known or AccountSummary()
            if row.stream_version > summary.position:
                summary = project(summary, read_event(row.stream_id, row))
                folded += 1
            summaries[row.stream_id] = summary
        for stream_id, summary in summaries.items():
            _save_summary(connection, stream_id, summary)
        if rows:
            _move_checkpoint(connection, rows[-1])
    return folded


def _events_after_checkpoint(
    connection: psycopg.Connection[tuple[object, ...]],
) -> list[_NewEventRow]:
    with connection.cursor(row_factory=class_row(_NewEventRow)) as cursor:
        return cursor.execute(
            """
            SELECT e.transaction_id::text AS transaction_id, e.global_position, e.stream_id,
                e.stream_version, e.event_type, e.event_version, e.payload
            FROM events e JOIN projection_checkpoints c ON c.name = %s
            WHERE (e.transaction_id, e.global_position) > (c.last_transaction_id, c.last_position)
                AND e.transaction_id < pg_snapshot_xmin(pg_current_snapshot())
            ORDER BY e.transaction_id, e.global_position
            """,
            (SUMMARY_PROJECTION,),
        ).fetchall()


def _save_summary(
    connection: psycopg.Connection[tuple[object, ...]], stream_id: str, summary: AccountSummary
) -> None:
    _ = connection.execute(
        """
        INSERT INTO account_summaries (stream_id, position, deposited, withdrawn, closed)
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT (stream_id) DO UPDATE SET position = EXCLUDED.position,
            deposited = EXCLUDED.deposited, withdrawn = EXCLUDED.withdrawn, closed = EXCLUDED.closed
        """,
        (stream_id, summary.position, summary.deposited, summary.withdrawn, summary.closed),
    )


def _move_checkpoint(
    connection: psycopg.Connection[tuple[object, ...]], last: _NewEventRow
) -> None:
    _ = connection.execute(
        """
        UPDATE projection_checkpoints SET last_transaction_id = %s::xid8, last_position = %s
        WHERE name = %s
        """,
        (last.transaction_id, last.global_position, SUMMARY_PROJECTION),
    )

"""Where an account's events are kept: a `Protocol`, and an in-memory implementation."""

from dataclasses import dataclass, field
from typing import Protocol, final

from ledger.core import Event


@final
@dataclass(frozen=True, slots=True)
class Conflict:
    """Another writer appended since the history was loaded; reload and decide again."""

    expected: int
    actual: int


class EventStore(Protocol):
    """An append-only event log for one account, with optimistic concurrency."""

    def load(self) -> tuple[Event, ...]:
        """Return the whole history, oldest event first."""
        ...

    def append(self, expected_len: int, events: tuple[Event, ...]) -> Conflict | None:
        """Append `events` only if the history still has `expected_len` events.

        Returns `Conflict` when another writer appended first, and `None` once the events are
        stored.
        """
        ...


@dataclass(slots=True)
class InMemoryEventStore:
    """An event store held in memory, for tests, simulations and the example CLI."""

    events: list[Event] = field(default_factory=list[Event])

    def load(self) -> tuple[Event, ...]:
        """Return the whole history, oldest event first."""
        return tuple(self.events)

    def append(self, expected_len: int, events: tuple[Event, ...]) -> Conflict | None:
        """Append `events` if nobody else appended since `expected_len`; see `EventStore`."""
        if len(self.events) != expected_len:
            return Conflict(expected=expected_len, actual=len(self.events))
        self.events.extend(events)
        return None

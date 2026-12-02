"""The imperative shell of the example ledger: it owns every effect, so the core stays pure.

`handle` loads the history from an `EventStore`, folds it with `ledger.core.replay`, asks
`ledger.core.decide` for new events and appends them. Storage sits behind a `Protocol`, so tests
and simulations use `InMemoryEventStore` and production can swap in a real backend.
"""

from ledger.shell.handler import HandleResult, handle
from ledger.shell.store import Conflict, EventStore, InMemoryEventStore

__all__ = ["Conflict", "EventStore", "HandleResult", "InMemoryEventStore", "handle"]

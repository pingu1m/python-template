"""The imperative shell of the bank-account example: it owns every effect, so the core stays pure.

`handle` loads the history from an `EventStore`, folds it with `ledger.core.replay`, asks
`ledger.core.decide` for new events and appends them. Storage sits behind a `Protocol`, so tests
and simulations use `InMemoryEventStore` and production uses `pg_store.PgEventStore`.

The other modules: `pg_store` (PostgreSQL store and the summary projection), `recorded` (corpus and
scenario files) and `telemetry` (OpenTelemetry and JSON logs, a no-op unless configured).
"""

from ledger.shell.handler import HandleResult, handle
from ledger.shell.store import Conflict, EventStore, InMemoryEventStore

__all__ = ["Conflict", "EventStore", "HandleResult", "InMemoryEventStore", "handle"]

"""The application step: load the history, ask the core, append the events."""

from ledger.core import (
    Command,
    DomainError,
    Event,
    ReplayError,
    UnexpectedEvent,
    decide,
    replay,
)
from ledger.shell.store import Conflict, EventStore

HandleResult = tuple[Event, ...] | DomainError | ReplayError | Conflict
"""The appended events, or why nothing was appended."""


def handle(store: EventStore, command: Command) -> HandleResult:
    """Handle one command end to end and return the events it appended.

    Returns the core's `DomainError` when the command is rejected, `UnexpectedEvent` when the
    stored history is corrupt, and `Conflict` when another writer got there first.
    """
    history = store.load()
    account = replay(history)
    if isinstance(account, UnexpectedEvent):
        return account
    decision = decide(account, command)
    if not isinstance(decision, tuple):
        return decision
    conflict = store.append(len(history), decision)
    return decision if conflict is None else conflict

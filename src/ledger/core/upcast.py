"""Stored events: how an event is written to a store, and how every stored version is read back.

A store keeps each event as a `StoredEvent`: a type name, a schema version and a weak-schema
payload. `encode` writes the current version; `upcast` reads every version this core still knows
into the current domain `Event`, or returns `UnreadableEvent`. Both are pure and total.

Changing an event (docs/persistence.md): add payload fields with defaults only; a rename, a
removal, or a new field an old reader would misread is a new `event_version` of that one event
type, read by a new case in `upcast`; never change what an old version means. The golden corpus in
`contracts/events/ledger/` holds old events every version must read.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import ClassVar, Final, final

from ledger.core.command import CommandId
from ledger.core.event import AccountClosed, AccountOpened, Deposited, Event, Withdrew
from ledger.core.money import MAX_MINOR_UNITS, Amount

CURRENT_VERSIONS: Final[Mapping[str, int]] = {
    "AccountOpened": 1,
    "Deposited": 1,
    "Withdrew": 1,
    "AccountClosed": 1,
}
"""The `event_version` `encode` writes for each type. Raise one only with its new `upcast` case."""


@final
@dataclass(frozen=True, slots=True)
class StoredEvent:
    """One event as a store keeps it: type name, schema version and a JSON-shaped payload."""

    event_type: str
    event_version: int
    payload: Mapping[str, object]


@final
@dataclass(frozen=True, slots=True)
class UnreadableEvent:
    """A stored event this core cannot read: an unknown type or version, or a malformed payload."""

    code: ClassVar[str] = "unreadable-event"

    event_type: str
    event_version: int


def encode(event: Event) -> StoredEvent:
    """Write `event` as the current version of its stored form."""
    match event:
        case AccountOpened(at):
            return _current("AccountOpened", {"at": at.number})
        case Deposited(at, amount):
            return _current("Deposited", {"at": at.number, "amount": amount.minor_units})
        case Withdrew(at, amount):
            return _current("Withdrew", {"at": at.number, "amount": amount.minor_units})
        case AccountClosed(at):
            return _current("AccountClosed", {"at": at.number})


def upcast(stored: StoredEvent) -> Event | UnreadableEvent:
    """Read a stored event of any known version as the current domain event.

    Each case matches one event type at one version, so a new version of one type is one new case.
    Payload fields this version does not know are ignored, so a newer writer's additions don't
    break an older reader.
    """
    unreadable = UnreadableEvent(stored.event_type, stored.event_version)
    at = _unsigned(stored.payload, "at")
    if at is None:
        return unreadable
    command = CommandId(at)
    amount = _unsigned(stored.payload, "amount")
    match stored.event_type, stored.event_version, amount:
        case "AccountOpened", 1, _:
            return AccountOpened(command)
        case "Deposited", 1, int():
            return Deposited(command, Amount(amount))
        case "Withdrew", 1, int():
            return Withdrew(command, Amount(amount))
        case "AccountClosed", 1, _:
            return AccountClosed(command)
        case _:
            return unreadable


def _current(event_type: str, payload: Mapping[str, object]) -> StoredEvent:
    """`payload` stored under `event_type` at that type's current version."""
    return StoredEvent(event_type, CURRENT_VERSIONS[event_type], payload)


def _unsigned(payload: Mapping[str, object], field: str) -> int | None:
    """The field as an integer in `0..=MAX_MINOR_UNITS`, or None when it is missing or not one."""
    value = payload.get(field)
    if type(value) is int and 0 <= value <= MAX_MINOR_UNITS:
        return value
    return None

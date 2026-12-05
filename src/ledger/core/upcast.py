"""Stored events: how an event is written to a store, and how every stored version is read back.

A store keeps each event as a `StoredEvent`: a type name, a schema version and a weak-schema
payload. `encode` writes the current version; `upcast` reads every version this core still knows
into the current domain `Event`, or returns `UnreadableEvent`. Both are pure and total.

Changing an event (docs/persistence.md): add payload fields with defaults only; a rename or a
removal is a new `event_version`, read by a new case in `upcast`; never change what an old version
means. The golden corpus in `contracts/events/ledger/` holds old events every version must read.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import ClassVar, Final, final

from ledger.core.command import CommandId
from ledger.core.event import AccountClosed, AccountOpened, Deposited, Event, Withdrew
from ledger.core.money import MAX_MINOR_UNITS, Amount

CURRENT_VERSION: Final = 1
"""The `event_version` `encode` writes. Raise it only together with a new case in `upcast`."""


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
            return StoredEvent("AccountOpened", CURRENT_VERSION, {"at": at})
        case Deposited(at, amount):
            return StoredEvent(
                "Deposited", CURRENT_VERSION, {"at": at, "amount": amount.minor_units}
            )
        case Withdrew(at, amount):
            return StoredEvent(
                "Withdrew", CURRENT_VERSION, {"at": at, "amount": amount.minor_units}
            )
        case AccountClosed(at):
            return StoredEvent("AccountClosed", CURRENT_VERSION, {"at": at})


def upcast(stored: StoredEvent) -> Event | UnreadableEvent:
    """Read a stored event of any known version as the current domain event.

    Payload fields this version does not know are ignored, so a newer writer's additions don't
    break an older reader.
    """
    unreadable = UnreadableEvent(stored.event_type, stored.event_version)
    at = _unsigned(stored.payload, "at")
    if stored.event_version != CURRENT_VERSION or at is None:
        return unreadable
    command = CommandId(at)
    amount = _unsigned(stored.payload, "amount")
    match stored.event_type, amount:
        case "AccountOpened", _:
            return AccountOpened(command)
        case "Deposited", int():
            return Deposited(command, Amount(amount))
        case "Withdrew", int():
            return Withdrew(command, Amount(amount))
        case "AccountClosed", _:
            return AccountClosed(command)
        case _:
            return unreadable


def _unsigned(payload: Mapping[str, object], field: str) -> int | None:
    """The field as an integer in `0..=MAX_MINOR_UNITS`, or None when it is missing or not one."""
    value = payload.get(field)
    if type(value) is int and 0 <= value <= MAX_MINOR_UNITS:
        return value
    return None

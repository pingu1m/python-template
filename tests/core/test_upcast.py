"""Stored events: every event survives `encode` then `upcast`, and bad stored events are refused."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from ledger.core import (
    CURRENT_VERSIONS,
    MAX_MINOR_UNITS,
    AccountClosed,
    AccountOpened,
    Amount,
    CommandId,
    Deposited,
    Event,
    StoredEvent,
    UnreadableEvent,
    Withdrew,
    encode,
    upcast,
)

UNSIGNED = st.integers(0, MAX_MINOR_UNITS)
"""Command ids and amounts: the whole `u64` range."""


def deposited(at: int, amount: int) -> Event:
    return Deposited(CommandId(at), Amount(amount))


def withdrew(at: int, amount: int) -> Event:
    return Withdrew(CommandId(at), Amount(amount))


EVENTS: st.SearchStrategy[Event] = st.one_of(
    UNSIGNED.map(lambda at: AccountOpened(CommandId(at))),
    st.builds(deposited, UNSIGNED, UNSIGNED),
    st.builds(withdrew, UNSIGNED, UNSIGNED),
    UNSIGNED.map(lambda at: AccountClosed(CommandId(at))),
)
"""Every event type, with ids and amounts anywhere in range."""


@given(EVENTS)
def test_upcasting_an_encoded_event_gives_it_back(event: Event) -> None:
    assert upcast(encode(event)) == event


def test_encode_writes_the_v1_shape_the_corpus_uses() -> None:
    assert encode(Deposited(CommandId(3), Amount(100))) == StoredEvent(
        "Deposited", 1, {"at": 3, "amount": 100}
    )
    assert encode(Withdrew(CommandId(5), Amount(30))) == StoredEvent(
        "Withdrew", 1, {"at": 5, "amount": 30}
    )
    assert encode(AccountOpened(CommandId(1))) == StoredEvent("AccountOpened", 1, {"at": 1})
    assert encode(AccountClosed(CommandId(9))) == StoredEvent("AccountClosed", 1, {"at": 9})


def test_fields_a_newer_writer_added_are_ignored() -> None:
    stored = StoredEvent("Deposited", 1, {"at": 3, "amount": 100, "note": "added later"})
    assert upcast(stored) == Deposited(CommandId(3), Amount(100))


@pytest.mark.parametrize(
    "stored",
    [
        pytest.param(StoredEvent("Renamed", 1, {"at": 1}), id="unknown type"),
        pytest.param(StoredEvent("AccountOpened", 2, {"at": 1}), id="unknown version"),
        pytest.param(StoredEvent("AccountOpened", 0, {"at": 1}), id="version zero"),
        pytest.param(StoredEvent("AccountOpened", 1, {}), id="missing id"),
        pytest.param(StoredEvent("AccountOpened", 1, {"at": "1"}), id="id as a string"),
        pytest.param(StoredEvent("AccountOpened", 1, {"at": True}), id="id as a bool"),
        pytest.param(StoredEvent("AccountOpened", 1, {"at": -1}), id="negative id"),
        pytest.param(
            StoredEvent("AccountClosed", 1, {"at": MAX_MINOR_UNITS + 1}), id="id too large"
        ),
        pytest.param(StoredEvent("Deposited", 1, {"at": 1}), id="deposit without amount"),
        pytest.param(StoredEvent("Withdrew", 1, {"at": 1}), id="withdrawal without amount"),
        pytest.param(StoredEvent("Withdrew", 1, {"at": 1, "amount": 1.0}), id="amount as a float"),
        pytest.param(
            StoredEvent("Deposited", 1, {"at": 1, "amount": MAX_MINOR_UNITS + 1}),
            id="amount too large",
        ),
    ],
)
def test_unreadable_stored_events_are_refused(stored: StoredEvent) -> None:
    assert upcast(stored) == UnreadableEvent(stored.event_type, stored.event_version)


def test_the_edges_of_the_range_are_readable() -> None:
    largest = StoredEvent("Withdrew", 1, {"at": MAX_MINOR_UNITS, "amount": MAX_MINOR_UNITS})
    assert upcast(largest) == Withdrew(CommandId(MAX_MINOR_UNITS), Amount(MAX_MINOR_UNITS))
    assert upcast(StoredEvent("AccountOpened", 1, {"at": 0})) == AccountOpened(CommandId(0))


def test_each_event_type_carries_its_own_current_version() -> None:
    samples = [
        AccountOpened(CommandId(1)),
        deposited(2, 3),
        withdrew(4, 1),
        AccountClosed(CommandId(5)),
    ]
    written = {encode(event).event_type: encode(event).event_version for event in samples}
    assert written == CURRENT_VERSIONS

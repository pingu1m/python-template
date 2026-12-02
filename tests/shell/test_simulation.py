"""Deterministic simulation: two clients race on one event store.

A Hypothesis state machine picks which client takes the next step: submit a command, load the
history, or decide on the loaded state and try to append. Every interleaving is reproducible from
Hypothesis's seed, with no threads and no timing. The invariants are the ones concurrency bugs
break: the stored history replays, every command a client was told was applied is stored, and no
command is stored twice.
"""

from dataclasses import dataclass, field
from typing import ClassVar

import pytest
from hypothesis import HealthCheck, settings
from hypothesis import strategies as st
from hypothesis.stateful import (
    RuleBasedStateMachine,
    initialize,
    invariant,
    rule,
    run_state_machine_as_test,
)

from ledger.core import (
    Account,
    Command,
    CommandId,
    CommandKind,
    Event,
    UnexpectedEvent,
    decide,
    replay,
)
from ledger.shell import Conflict, EventStore, InMemoryEventStore
from tests.strategies import command_kinds

CLIENTS = st.sampled_from([0, 1])
"""The two racing clients, by index."""

WORK = st.lists(command_kinds(), min_size=1, max_size=8)
"""The commands one client works through, in order."""

SIMULATION = settings(
    max_examples=200, stateful_step_count=40, suppress_health_check=[HealthCheck.too_slow]
)
"""Enough interleavings to find the lost-update races below in well under a second each."""


@dataclass
class Client:
    """One simulated client: its remaining commands, the one in flight, and its last load."""

    pending: list[CommandKind]
    in_flight: Command | None = None
    loaded: tuple[int, Account] | None = None


@dataclass
class StoreWithoutLengthCheck:
    """A broken store that ignores the expected length, to show the simulation catches it."""

    events: list[Event] = field(default_factory=list[Event])

    def load(self) -> tuple[Event, ...]:
        return tuple(self.events)

    def append(self, expected_len: int, events: tuple[Event, ...]) -> Conflict | None:
        del expected_len
        self.events.extend(events)
        return None


class ConcurrentClients(RuleBasedStateMachine):
    """Two clients sharing one store, each retrying a conflicted command with the same id."""

    store_type: ClassVar[type[EventStore]] = InMemoryEventStore

    def __init__(self) -> None:
        super().__init__()
        self.store: EventStore = self.store_type()
        self.clients: list[Client] = []
        self.reported: list[CommandId] = []
        self.issued: int = 0

    @initialize(first=WORK, second=WORK)
    def start(self, first: list[CommandKind], second: list[CommandKind]) -> None:
        self.clients = [Client(first), Client(second)]

    @rule(client=CLIENTS)
    def step(self, client: int) -> None:
        """Load the history, or decide the next command on the loaded state and try to append."""
        state = self.clients[client]
        if not state.pending:
            return
        if state.loaded is None:
            history = self.store.load()
            account = replay(history)
            assert isinstance(account, Account), "the stored history must replay"
            state.loaded = (len(history), account)
            return
        length, account = state.loaded
        state.loaded = None
        if state.in_flight is None:
            self.issued += 1
            state.in_flight = Command(CommandId(self.issued), state.pending[0])
        decision = decide(account, state.in_flight)
        if isinstance(decision, tuple):
            if self.store.append(length, decision) is not None:
                return
            landed = self.store.load()[length : length + len(decision)]
            assert landed == decision, "the events must extend the history they were decided on"
            self.reported.append(state.in_flight.id)
        state.in_flight = None
        _ = state.pending.pop(0)

    @invariant()
    def history_replays(self) -> None:
        assert not isinstance(replay(self.store.load()), UnexpectedEvent)

    @invariant()
    def reported_commands_are_stored_exactly_once(self) -> None:
        stored = [event.at for event in self.store.load()]
        assert len(stored) == len(set(stored)), "a command was applied twice"
        lost = set(self.reported) - set(stored)
        assert not lost, f"reported applied but never stored: {lost}"


def test_concurrent_clients_never_lose_or_duplicate_commands() -> None:
    run_state_machine_as_test(ConcurrentClients, settings=SIMULATION)


class AgainstStoreWithoutLengthCheck(ConcurrentClients):
    """The same clients, against a store that lets stale writes through."""

    store_type: ClassVar[type[EventStore]] = StoreWithoutLengthCheck


def test_the_simulation_catches_a_store_without_the_length_check() -> None:
    caught = settings(SIMULATION, derandomize=True, database=None, print_blob=False)
    with pytest.raises(AssertionError):
        run_state_machine_as_test(AgainstStoreWithoutLengthCheck, settings=caught)

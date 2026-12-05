"""Recorded histories read from files: golden corpus streams and contract scenarios.

`replay-check` and the tests read the same two formats through this module:

- a corpus file (`contracts/events/ledger/v1/*.json`): one stream of stored events, parsed with
  Pydantic in strict mode and upcast by the core;
- a scenario file (`contracts/ledger/*.scenario`): `<id> <command> => <outcome>` lines, run through
  `handle` on an in-memory store to produce the events they record.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import ClassVar, Final, final

from pydantic import BaseModel, ConfigDict, Field, JsonValue, TypeAdapter

from ledger.core import (
    MAX_MINOR_UNITS,
    Amount,
    CloseAccount,
    Command,
    CommandId,
    CommandKind,
    Deposit,
    Event,
    OpenAccount,
    StoredEvent,
    UnreadableEvent,
    Withdraw,
    upcast,
)
from ledger.shell.handler import handle
from ledger.shell.store import InMemoryEventStore


class CorpusEvent(BaseModel):
    """One stored event in a corpus file."""

    model_config: ClassVar[ConfigDict] = ConfigDict(strict=True, extra="forbid", frozen=True)

    stream_version: int = Field(ge=1)
    event_type: str
    event_version: int = Field(ge=1)
    payload: dict[str, JsonValue]


class CorpusStream(BaseModel):
    """A corpus file: one stream id and its stored events, oldest first."""

    model_config: ClassVar[ConfigDict] = ConfigDict(strict=True, extra="forbid", frozen=True)

    stream_id: str
    events: list[CorpusEvent]


CORPUS_STREAM: Final = TypeAdapter(CorpusStream)
"""Parses one corpus file; built once because building a validator is the slow part."""


def read_corpus_stream(text: str) -> tuple[str, tuple[Event | UnreadableEvent, ...]]:
    """Parse a corpus file and upcast its events; return the stream id and the events.

    Raises:
        pydantic.ValidationError: when the file is not a well-formed corpus stream.
    """
    stream = CORPUS_STREAM.validate_json(text)
    events = tuple(
        upcast(StoredEvent(event.event_type, event.event_version, event.payload))
        for event in stream.events
    )
    return stream.stream_id, events


@final
@dataclass(frozen=True, slots=True)
class ScenarioStep:
    """One line of a scenario: where it is, the command, and the outcome it expects."""

    line: int
    command: Command
    expected: str


def parse_scenario_command(text: str) -> Command | None:
    """Parse `<id> <open | deposit N | withdraw N | close>`, or return None if it is not one."""
    match text.split():
        case [first, name, *rest] if all(word.isdigit() for word in (first, *rest)):
            numbers = [int(word) for word in (first, *rest)]
        case _:
            return None
    if any(number > MAX_MINOR_UNITS for number in numbers):
        return None
    kind = _scenario_kind(name, numbers[1:])
    return None if kind is None else Command(CommandId(numbers[0]), kind)


def _scenario_kind(name: str, amounts: Sequence[int]) -> CommandKind | None:
    match name, amounts:
        case "open", []:
            return OpenAccount()
        case "deposit", [amount]:
            return Deposit(Amount(amount))
        case "withdraw", [amount]:
            return Withdraw(Amount(amount))
        case "close", []:
            return CloseAccount()
        case _:  # pragma: no mutate -- an equivalent mutant: falling off the end also returns None
            return None


def parse_scenario(text: str) -> list[ScenarioStep] | str:
    """Parse a scenario file; return its steps, or the first malformed line and why."""
    steps: list[ScenarioStep] = []
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        command_text, arrow, expected = line.partition("=>")
        command = parse_scenario_command(command_text) if arrow else None
        if command is None:
            return f"line {number}: not `<id> <command> => <outcome>`: {line!r}"
        steps.append(ScenarioStep(number, command, expected.strip()))
    return steps


def scenario_events(steps: Sequence[ScenarioStep]) -> tuple[Event, ...]:
    """Run the steps' commands through `handle` on a fresh in-memory store; return what it holds."""
    store = InMemoryEventStore()
    for step in steps:
        _ = handle(store, step.command)
    return store.load()

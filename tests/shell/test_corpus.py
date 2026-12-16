"""The golden corpus still replays, and the recorded-history formats refuse malformed input.

Every file in `contracts/events/ledger/v1/` must upcast and replay to the state recorded for it in
`expected-state.json`. A failure means the core can no longer read events it once wrote: add an
upcaster, never edit the corpus (tidy refuses that).
"""

import json
from pathlib import Path
from typing import ClassVar, Final

import pytest
from pydantic import BaseModel, ConfigDict, TypeAdapter, ValidationError

from ledger.core import (
    Account,
    AccountOpened,
    AccountSummary,
    Amount,
    CloseAccount,
    Closed,
    Command,
    CommandId,
    Deposit,
    Deposited,
    Event,
    Open,
    OpenAccount,
    Unopened,
    UnreadableEvent,
    Withdraw,
    catch_up,
    replay,
)
from ledger.shell.recorded import (
    ScenarioStep,
    parse_scenario,
    parse_scenario_command,
    read_corpus_stream,
    scenario_events,
)

CORPUS: Final = Path(__file__).parents[2] / "contracts" / "events" / "ledger" / "v1"
"""The version-1 golden corpus."""

STREAM_FILES: Final = sorted(
    path for path in CORPUS.glob("*.json") if path.name != "expected-state.json"
)
"""Every corpus stream; each one is its own test."""


class ExpectedSummary(BaseModel):
    """The summary a corpus stream must project to."""

    model_config: ClassVar[ConfigDict] = ConfigDict(strict=True, extra="forbid")

    position: int
    deposited: int
    withdrawn: int
    closed: bool


class ExpectedState(BaseModel):
    """The state a corpus stream must replay to."""

    model_config: ClassVar[ConfigDict] = ConfigDict(strict=True, extra="forbid")

    status: str
    balance: int
    applied: list[int]
    summary: ExpectedSummary


EXPECTED: Final = TypeAdapter(dict[str, ExpectedState]).validate_json(
    (CORPUS / "expected-state.json").read_text()
)
"""Each stream file's expected state, by file name."""


def status_name(account: Account) -> str:
    """The status as `expected-state.json` spells it."""
    match account.status:
        case Unopened():
            return "unopened"
        case Open():
            return "open"
        case Closed():
            return "closed"


def readable(events: tuple[Event | UnreadableEvent, ...]) -> list[Event]:
    """The events, asserting none of them is unreadable."""
    unreadable = [event for event in events if isinstance(event, UnreadableEvent)]
    assert unreadable == []
    return [event for event in events if not isinstance(event, UnreadableEvent)]


def test_every_stream_file_has_an_expected_state() -> None:
    assert STREAM_FILES
    assert {path.name for path in STREAM_FILES} == set(EXPECTED)


@pytest.mark.parametrize("path", STREAM_FILES, ids=[path.name for path in STREAM_FILES])
def test_the_corpus_replays_to_its_expected_state(path: Path) -> None:
    _, events = read_corpus_stream(path.read_text())
    log = readable(events)
    account = replay(log)
    assert isinstance(account, Account)
    expected = EXPECTED[path.name]
    assert status_name(account) == expected.status
    assert account.balance().minor_units == expected.balance
    assert sorted(command.number for command in account.applied) == expected.applied
    summary = catch_up(AccountSummary(), log)
    totals = expected.summary
    assert summary == AccountSummary(
        totals.position, totals.deposited, totals.withdrawn, totals.closed
    )


def test_a_corpus_stream_keeps_its_id_and_every_version() -> None:
    event: dict[str, object] = {
        "stream_version": 1,
        "event_type": "AccountOpened",
        "payload": {"at": 2},
    }
    newer = {**event, "stream_version": 2, "event_version": 7}
    text = json.dumps({"stream_id": "s", "events": [{**event, "event_version": 1}, newer]})
    stream_id, events = read_corpus_stream(text)
    assert stream_id == "s"
    assert events == (AccountOpened(CommandId(2)), UnreadableEvent("AccountOpened", 7))


def one_event(**fields: object) -> str:
    """A corpus stream holding one opening event, with `fields` replaced."""
    event: dict[str, object] = {
        "stream_version": 1,
        "event_type": "AccountOpened",
        "event_version": 1,
        "payload": {},
    }
    return json.dumps({"stream_id": "s", "events": [event | fields]})


@pytest.mark.parametrize(
    "text",
    [
        pytest.param('{"stream_id": "s"}', id="no events"),
        pytest.param('{"stream_id": "s", "events": [], "extra": 1}', id="unknown field"),
        pytest.param(one_event(stream_version="1"), id="version as a string"),
        pytest.param(one_event(stream_version=0), id="stream version zero"),
        pytest.param(one_event(event_version=0), id="event version zero"),
    ],
)
def test_a_malformed_corpus_stream_is_refused(text: str) -> None:
    with pytest.raises(ValidationError):
        _ = read_corpus_stream(text)


def test_scenario_lines_parse_into_steps() -> None:
    steps = parse_scenario("# a comment\n\n1 open => opened\n2 deposit 5 => deposited 5\n")
    assert isinstance(steps, list)
    assert steps == [
        ScenarioStep(3, Command(CommandId(1), OpenAccount()), "opened"),
        ScenarioStep(4, Command(CommandId(2), Deposit(Amount(5))), "deposited 5"),
    ]
    assert scenario_events(steps) == (
        AccountOpened(CommandId(1)),
        Deposited(CommandId(2), Amount(5)),
    )


@pytest.mark.parametrize(
    ("text", "command"),
    [
        ("1 open", Command(CommandId(1), OpenAccount())),
        (" 7  withdraw  3 ", Command(CommandId(7), Withdraw(Amount(3)))),
        (f"0 deposit {2**64 - 1}", Command(CommandId(0), Deposit(Amount(2**64 - 1)))),
        ("2 close", Command(CommandId(2), CloseAccount())),
    ],
)
def test_every_command_spelling_parses(text: str, command: Command) -> None:
    assert parse_scenario_command(text) == command


@pytest.mark.parametrize(
    "text",
    [
        "open",
        "1",
        "x open",
        "1 open 5",
        "1 deposit",
        "1 deposit x",
        "1 deposit -5",
        "1 close 2",
        "1 transfer 5",
        f"{2**64} open",
        f"1 deposit {2**64}",
    ],
)
def test_a_malformed_scenario_command_is_refused(text: str) -> None:
    assert parse_scenario_command(text) is None


def test_only_the_first_arrow_ends_the_command() -> None:
    steps = parse_scenario("1 open => a => b\n")
    assert not isinstance(steps, str)
    assert [step.expected for step in steps] == ["a => b"]


def test_a_malformed_scenario_line_names_its_line() -> None:
    assert parse_scenario("1 open => opened\n1 open\n") == (
        "line 2: not `<id> <command> => <outcome>`: '1 open'"
    )
    assert parse_scenario("1 jump => opened\n") == (
        "line 1: not `<id> <command> => <outcome>`: '1 jump => opened'"
    )

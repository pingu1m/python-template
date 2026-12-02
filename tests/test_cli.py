"""The trust boundary: what the CLI accepts, and everything it must refuse before the core."""

import io
import json
import sys

import pytest

from ledger.cli import main, parse_command, run
from ledger.core import MAX_MINOR_UNITS, AccountOpened, Amount, Command, CommandId, Deposit
from ledger.shell import InMemoryEventStore
from tests.shell.test_handler import AlwaysConflicts


def test_a_session_prints_one_outcome_per_line() -> None:
    lines = [
        '{"id": 1, "command": "open"}',
        "",
        '{"id": 2, "command": "deposit", "amount": 5}',
        '{"id": 3, "command": "withdraw", "amount": 9}',
        '{"id": 4, "command": "close"}',
    ]
    outcomes = [json.loads(line) for line in run(lines, InMemoryEventStore())]
    assert outcomes == [
        {"id": 1, "outcome": "opened"},
        {"id": 2, "outcome": "deposited 5"},
        {"id": 3, "outcome": "error insufficient-funds"},
        {"id": 4, "outcome": "error non-zero-balance"},
    ]


def test_a_valid_line_becomes_a_command() -> None:
    line = f'{{"id": 7, "command": "deposit", "amount": {MAX_MINOR_UNITS}}}'
    assert parse_command(line) == Command(CommandId(7), Deposit(Amount(MAX_MINOR_UNITS)))


@pytest.mark.parametrize(
    "line",
    [
        pytest.param('{"id": 1, "command": "deposit", "amount": "5"}', id="string for a number"),
        pytest.param('{"id": 1, "command": "deposit", "amount": 5.0}', id="float"),
        pytest.param('{"id": 1, "command": "deposit", "amount": true}', id="bool"),
        pytest.param('{"id": 1, "command": "deposit", "amount": null}', id="null"),
        pytest.param('{"id": 1, "command": "deposit"}', id="missing amount"),
        pytest.param('{"id": 1, "command": "deposit", "amount": -1}', id="negative"),
        pytest.param(f'{{"id": 1, "command": "deposit", "amount": {2**64}}}', id="too large"),
        pytest.param('{"id": 1, "command": "deposit", "amount": NaN}', id="NaN"),
        pytest.param('{"id": 1, "command": "deposit", "amount": Infinity}', id="Infinity"),
        pytest.param('{"id": 1, "command": "open", "amount": 5}', id="unknown field"),
        pytest.param('{"id": 1, "command": "transfer"}', id="unknown command"),
        pytest.param('{"command": "open"}', id="missing id"),
        pytest.param('{"id": "1", "command": "open"}', id="string id"),
        pytest.param("[1, 2]", id="not an object"),
        pytest.param("1 open", id="not JSON"),
    ],
)
def test_the_boundary_rejects(line: str) -> None:
    assert isinstance(parse_command(line), str)


def test_a_rejection_names_the_field_and_the_reason() -> None:
    line = '{"id": 1, "command": "deposit", "amount": "5"}'
    assert parse_command(line) == "deposit.amount: Input should be a valid integer"
    not_json = parse_command("1 open")
    assert isinstance(not_json, str)
    assert not_json.startswith("line: Invalid JSON")


def test_store_failures_are_reported() -> None:
    corrupt = InMemoryEventStore([AccountOpened(CommandId(1)), AccountOpened(CommandId(2))])
    lines = ['{"id": 3, "command": "open"}']
    assert json.loads(next(run(lines, corrupt))) == {"id": 3, "outcome": "corrupt history"}
    assert json.loads(next(run(lines, AlwaysConflicts()))) == {"id": 3, "outcome": "conflict"}


def test_main_reads_stdin_and_writes_stdout(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "stdin", io.StringIO('{"id": 1, "command": "open"}\n'))
    main()
    assert capsys.readouterr().out == '{"id": 1, "outcome": "opened"}\n'


def test_a_rejected_line_is_reported_and_the_session_goes_on() -> None:
    lines = ['{"id": 1, "command": "open", "extra": 1}', '{"id": 1, "command": "open"}']
    outcomes = [json.loads(line) for line in run(lines, InMemoryEventStore())]
    assert "invalid" in outcomes[0]
    assert outcomes[1] == {"id": 1, "outcome": "opened"}

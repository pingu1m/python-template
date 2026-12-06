"""`replay-check`: a clean history passes, and every kind of bad history fails it."""

import subprocess
import sys
from pathlib import Path

import psycopg
import pytest

from ledger.core import AccountOpened, Amount, CommandId, Deposited
from ledger.replay_check import EXPECTED_STATE, USAGE, main
from ledger.shell.pg_store import PgEventStore, catch_up_summaries

ROOT = Path(__file__).parents[1]
"""The repository root."""

SCENARIO = ROOT / "contracts" / "ledger" / "basic.scenario"
"""The shared contract scenario."""

CORPUS = ROOT / "contracts" / "events" / "ledger" / "v1"
"""The golden corpus folder."""


def test_the_scenario_and_every_corpus_stream_pass(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([str(SCENARIO), str(CORPUS)]) == 0
    lines = capsys.readouterr().out.splitlines()
    streams = [path for path in sorted(CORPUS.glob("*.json")) if path.name != EXPECTED_STATE]
    assert lines[0] == f"{SCENARIO}: ok"
    assert [line.split(" (")[0] for line in lines[1:]] == [str(path) for path in streams]
    assert all(line.endswith("): ok") for line in lines[1:])
    assert f"{CORPUS / '0001-open-deposit-withdraw-close.json'} (account-1): ok" in lines


def test_a_single_corpus_file_passes(capsys: pytest.CaptureFixture[str]) -> None:
    path = CORPUS / "0002-largest-amount-and-unordered-ids.json"
    assert main([str(path)]) == 0
    assert capsys.readouterr().out == f"{path} (account-2): ok\n"


def corpus_text(*events: str) -> str:
    """A corpus stream `s` holding the given event objects."""
    return '{"stream_id": "s", "events": [' + ", ".join(events) + "]}"


OPENED = (
    '{"stream_version": 1, "event_type": "AccountOpened", "event_version": 1, "payload": {"at": 1}}'
)
"""A readable first event."""


def opened(stream_version: int, event_version: int) -> str:
    """`OPENED` at another stream version and event version."""
    return OPENED.replace('"event_version": 1', f'"event_version": {event_version}').replace(
        '"stream_version": 1', f'"stream_version": {stream_version}'
    )


@pytest.mark.parametrize(
    ("text", "line"),
    [
        pytest.param(
            corpus_text(OPENED, opened(2, 1)), "PATH (s): FAILED replay-matches", id="no replay"
        ),
        pytest.param(
            corpus_text(opened(1, 2)),
            "PATH (s): FAILED unreadable-event AccountOpened v2",
            id="unknown version",
        ),
        pytest.param(
            corpus_text(opened(1, 2), opened(2, 3)),
            "PATH (s): FAILED unreadable-event AccountOpened v2, unreadable-event AccountOpened v3",
            id="two unknown versions",
        ),
        pytest.param(
            '{"stream_id": 1}', "PATH: FAILED not a corpus stream: 2 problems", id="malformed"
        ),
    ],
)
def test_a_bad_corpus_file_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], text: str, line: str
) -> None:
    path = tmp_path / "bad.json"
    _ = path.write_text(text)
    assert main([str(path)]) == 1
    assert capsys.readouterr().out == line.replace("PATH", str(path)) + "\n"


def test_a_malformed_scenario_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "bad.scenario"
    _ = path.write_text("1 jump => opened\n")
    assert main([str(path)]) == 1
    assert (
        capsys.readouterr().out
        == f"{path}: FAILED line 1: not `<id> <command> => <outcome>`: '1 jump => opened'\n"
    )


def test_an_unknown_file_kind_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "notes.txt"
    _ = path.write_text("")
    assert main([str(path)]) == 1
    assert capsys.readouterr().out == (
        f"{path}: FAILED not a .scenario or .json file, or a folder of them\n"
    )


def test_an_empty_folder_fails_because_nothing_was_checked(tmp_path: Path) -> None:
    _ = (tmp_path / "expected-state.json").write_text("{}")
    assert main([str(tmp_path)]) == 1


@pytest.mark.parametrize("argv", [[], ["--database-url"], ["--help"], ["--database-url", "a", "b"]])
def test_wrong_arguments_print_the_usage(
    argv: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(argv) == 2
    assert capsys.readouterr().err == USAGE + "\n"
    assert "replay-check PATH..." in USAGE


def test_the_module_entry_point_runs_it() -> None:
    done = subprocess.run(  # noqa: S603 -- runs this interpreter on this package, fixed arguments
        [sys.executable, "-m", "ledger", "replay-check", str(SCENARIO)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert (done.returncode, done.stdout) == (0, f"{SCENARIO}: ok\n")


def test_a_database_is_checked_stream_by_stream(
    database_url: str, capsys: pytest.CaptureFixture[str]
) -> None:
    with psycopg.connect(database_url, autocommit=True) as connection:
        good = (AccountOpened(CommandId(1)), Deposited(CommandId(2), Amount(5)))
        assert PgEventStore(connection, "good").append(0, good) is None
        assert catch_up_summaries(connection) == 2
        assert main(["--database-url", database_url]) == 0
        assert capsys.readouterr().out == "good: ok\n"
        _ = connection.execute("UPDATE account_summaries SET deposited = 6")
        _ = connection.execute("""
            INSERT INTO events (stream_id, stream_version, event_type, event_version, payload)
            VALUES ('bad', 1, 'AccountOpened', 5, '{"at": 1}')
        """)
        assert main(["--database-url", database_url]) == 1
    assert capsys.readouterr().out.splitlines() == [
        "bad: FAILED stream 'bad': cannot read AccountOpened version 5",
        "good: FAILED projection-matches-replay",
    ]

"""`python -m ledger replay-check`: re-check the spec's invariants on recorded histories.

    python -m ledger replay-check PATH...                 scenario files, corpus files or folders
    python -m ledger replay-check --database-url URL      every stream in a PostgreSQL store

Each history is folded through `evolve` from the initial state and checked with
`ledger.core.violated_invariants`; a stored projection is compared with a fresh fold. One line per
stream is printed, and the exit code is 1 when any stream breaks an invariant or can't be read. The
gate runs it on `contracts/ledger/basic.scenario` and the golden corpus; in production, run it on
a schedule against the store and alert when it fails (docs/operations.md).
"""

import sys
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Final

import psycopg
from pydantic import ValidationError

from ledger.core import UnreadableEvent, violated_invariants
from ledger.shell.pg_store import (
    PgEventStore,
    StoredEventUnreadableError,
    load_summary,
    stream_ids,
)
from ledger.shell.recorded import parse_scenario, read_corpus_stream, scenario_events

USAGE: Final = (__doc__ or "").split("\n\n")[1]
"""The two ways to call the command, from this module's docstring."""

EXPECTED_STATE: Final = "expected-state.json"
"""The corpus file that holds expected states, not a stream; skipped when reading a folder."""

type Report = tuple[str, tuple[str, ...]]
"""One stream's name and the problems found in it (none when it passes)."""


def main(argv: Sequence[str]) -> int:
    """Check every history `argv` names, print one line per stream, return the exit code."""
    match argv:
        case ["--database-url", url]:
            reports = list(database_reports(url))
        case [first, *_] if not first.startswith("-"):
            reports = [report for name in argv for report in file_reports(Path(name))]
        case _:
            _ = sys.stderr.write(USAGE + "\n")
            return 2
    for name, problems in reports:
        verdict = "ok" if not problems else "FAILED " + ", ".join(problems)
        _ = sys.stdout.write(f"{name}: {verdict}\n")
    return 1 if not reports or any(problems for _, problems in reports) else 0


def file_reports(path: Path) -> Iterator[Report]:
    """Check a scenario file, a corpus file, or every corpus file in a folder."""
    if path.is_dir():
        for child in sorted(path.glob("*.json")):
            if child.name != EXPECTED_STATE:
                yield corpus_report(child)
    elif path.suffix == ".scenario":
        yield scenario_report(path)
    elif path.suffix == ".json":
        yield corpus_report(path)
    else:
        yield str(path), ("not a .scenario or .json file, or a folder of them",)


def scenario_report(path: Path) -> Report:
    """Run a scenario's commands through the shell and check the events it stored."""
    steps = parse_scenario(path.read_text())
    if isinstance(steps, str):
        return str(path), (steps,)
    return str(path), violated_invariants(scenario_events(steps))


def corpus_report(path: Path) -> Report:
    """Upcast a corpus stream and check the events it replays to."""
    try:
        stream_id, events = read_corpus_stream(path.read_text())
    except ValidationError as error:
        return str(path), (f"not a corpus stream: {error.error_count()} problems",)
    name = f"{path} ({stream_id})"
    unreadable = [event for event in events if isinstance(event, UnreadableEvent)]
    if unreadable:
        return name, tuple(f"{e.code} {e.event_type} v{e.event_version}" for e in unreadable)
    return name, violated_invariants([e for e in events if not isinstance(e, UnreadableEvent)])


def database_reports(url: str) -> Iterator[Report]:
    """Check every stream in a PostgreSQL store against its stored account summary."""
    with psycopg.connect(url) as connection:
        for stream_id in stream_ids(connection):
            try:
                events = PgEventStore(connection, stream_id).load()
            except StoredEventUnreadableError as error:
                yield stream_id, (str(error),)
                continue
            yield stream_id, violated_invariants(events, load_summary(connection, stream_id))

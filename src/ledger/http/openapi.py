"""Generate the API contract, `contracts/api/ledger.openapi.json`, or check it is current.

    python -m ledger.http.openapi --write PATH    write the contract from the application
    python -m ledger.http.openapi --check PATH    exit 1 when PATH differs from a fresh one

The gate runs `--check`, so a change to the endpoints or the schemas fails until the contract is
regenerated, which puts the API change in front of its owner. The Rust template serves the same
contract and the TypeScript template generates its client types from this file.

The file is exactly what the service serves at `/openapi.json` (`ledger.http.contract` removes the
tool-specific parts from both).
"""

import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Final

from ledger.http.app import InMemoryStores, create_app
from ledger.shell.telemetry import CommandTelemetry

USAGE: Final = (__doc__ or "").split("\n\n")[1]
"""The two ways to call the command, from this module's docstring."""


def contract() -> str:
    """The served OpenAPI document as stable, indented JSON with a final newline."""
    app = create_app(
        InMemoryStores(),  # pragma: no mutate -- the schema doesn't depend on the stores
        CommandTelemetry.from_global(),  # pragma: no mutate -- nor on the telemetry
    )
    document = app.openapi()
    return json.dumps(document, indent=2, sort_keys=True) + "\n"


def main(argv: Sequence[str]) -> int:
    """Write or check the contract file named in `argv`; return the exit code."""
    match argv:
        case ["--write", name]:
            _ = Path(name).write_text(contract())
            return 0
        case ["--check", name]:
            path = Path(name)
        case _:
            _ = sys.stderr.write(USAGE + "\n")
            return 2
    if path.is_file() and path.read_text() == contract():
        return 0
    _ = sys.stderr.write(
        f"{path} is out of date; run `uv run python -m ledger.http.openapi --write {path}`\n"
    )
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

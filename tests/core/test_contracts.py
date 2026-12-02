"""Runs the human-owned acceptance scenarios in `contracts/ledger/*.scenario`.

The files use the same format as the Rust template's, so both cores pass the same contract. A
failing scenario means the code changed behavior, not that the scenario is wrong.
"""

from pathlib import Path

import pytest

from ledger.core import (
    Account,
    Amount,
    CloseAccount,
    Command,
    CommandId,
    CommandKind,
    Deposit,
    OpenAccount,
    UnexpectedEvent,
    Withdraw,
    decide,
    describe,
    evolve,
)

CONTRACTS = Path(__file__).parents[2] / "contracts" / "ledger"
"""Where the ledger's scenarios live."""

SCENARIOS = sorted(CONTRACTS.glob("*.scenario"))
"""Every scenario file; each one becomes its own test."""


def parse_command(text: str) -> Command:
    """Parse `<id> <open | deposit N | withdraw N | close>`."""
    match text.split():
        case [number, "open"]:
            kind: CommandKind = OpenAccount()
        case [number, "deposit", amount]:
            kind = Deposit(Amount(int(amount)))
        case [number, "withdraw", amount]:
            kind = Withdraw(Amount(int(amount)))
        case [number, "close"]:
            kind = CloseAccount()
        case _:
            pytest.fail(f"not a command: {text!r}")
    return Command(CommandId(int(number)), kind)


def test_scenarios_exist() -> None:
    assert SCENARIOS, f"no scenarios in {CONTRACTS}"


@pytest.mark.parametrize("path", SCENARIOS, ids=[path.name for path in SCENARIOS])
def test_every_ledger_scenario_holds(path: Path) -> None:
    account = Account()
    for number, raw in enumerate(path.read_text().splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        command, expected = line.split("=>")
        decision = decide(account, parse_command(command))
        assert describe(decision) == expected.strip(), f"{path.name}:{number}: {line}"
        for event in decision if isinstance(decision, tuple) else ():
            evolved = evolve(account, event)
            assert not isinstance(evolved, UnexpectedEvent), "decide only emits replayable events"
            account = evolved

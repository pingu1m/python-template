"""Runs the human-owned acceptance scenarios in `contracts/ledger/*.scenario`.

The files use the same format as the Rust template's, so both cores pass the same contract. A
failing scenario means the code changed behavior, not that the scenario is wrong. The format is
parsed by `ledger.shell.recorded`, which `replay-check` reads the files with too.
"""

from pathlib import Path

import pytest

from ledger.core import Account, UnexpectedEvent, decide, describe, evolve
from ledger.shell.recorded import parse_scenario

CONTRACTS = Path(__file__).parents[2] / "contracts" / "ledger"
"""Where the ledger's scenarios live."""

SCENARIOS = sorted(CONTRACTS.glob("*.scenario"))
"""Every scenario file; each one becomes its own test."""


def test_scenarios_exist() -> None:
    assert SCENARIOS, f"no scenarios in {CONTRACTS}"


@pytest.mark.parametrize("path", SCENARIOS, ids=[path.name for path in SCENARIOS])
def test_every_ledger_scenario_holds(path: Path) -> None:
    steps = parse_scenario(path.read_text())
    assert not isinstance(steps, str), f"{path.name}: {steps}"
    account = Account()
    for step in steps:
        decision = decide(account, step.command)
        assert describe(decision) == step.expected, f"{path.name}:{step.line}"
        for event in decision if isinstance(decision, tuple) else ():
            evolved = evolve(account, event)
            assert not isinstance(evolved, UnexpectedEvent), "decide only emits replayable events"
            account = evolved

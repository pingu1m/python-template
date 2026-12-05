"""Runs the human-owned acceptance scenarios in `contracts/ledger/*.scenario`.

The files use the same format as the Rust template's, so both cores pass the same contract. A
failing scenario means the code changed behavior, not that the scenario is wrong. The format is
parsed by `ledger.shell.recorded`, which `replay-check` reads the files with too.

A `*.scenario.pending` file is a scenario of the spec's next version, merged by a spec PR before
its implementation (docs/spec-governance.md#changing-an-approved-spec). It must not hold yet: once
the core satisfies it, the implementation PR renames it to `.scenario`, and from then on it holds.
"""

from pathlib import Path

import pytest

from ledger.core import Account, UnexpectedEvent, decide, describe, evolve
from ledger.shell.recorded import parse_scenario

CONTRACTS = Path(__file__).parents[2] / "contracts" / "ledger"
"""Where the example's scenarios live."""

SCENARIOS = sorted(CONTRACTS.glob("*.scenario"))
"""Every scenario file; each one becomes its own test."""

PENDING = sorted(CONTRACTS.glob("*.scenario.pending"))
"""Scenarios of the spec's next version, which the core must not satisfy yet."""


def scenario_problem(text: str) -> str | None:
    """Where the core first disagrees with a scenario's text, or None when it holds throughout."""
    steps = parse_scenario(text)
    if isinstance(steps, str):
        return steps
    account = Account()
    for step in steps:
        decision = decide(account, step.command)
        if describe(decision) != step.expected:
            return f"line {step.line}: expected {step.expected}, got {describe(decision)}"
        for event in decision if isinstance(decision, tuple) else ():
            evolved = evolve(account, event)
            assert not isinstance(evolved, UnexpectedEvent), "decide only emits replayable events"
            account = evolved
    return None


def test_scenarios_exist() -> None:
    assert SCENARIOS, f"no scenarios in {CONTRACTS}"


@pytest.mark.parametrize("path", SCENARIOS, ids=[path.name for path in SCENARIOS])
def test_every_ledger_scenario_holds(path: Path) -> None:
    assert scenario_problem(path.read_text()) is None, path.name


def test_no_pending_scenario_holds_yet() -> None:
    holding = [path.name for path in PENDING if scenario_problem(path.read_text()) is None]
    assert holding == [], "the core satisfies these; rename each to `.scenario`"


def test_a_scenario_the_core_breaks_is_reported_at_its_line() -> None:
    assert scenario_problem("1 open => opened\n2 open => opened\n") == (
        "line 2: expected opened, got error already-open"
    )
    assert scenario_problem("1 open => opened\n") is None

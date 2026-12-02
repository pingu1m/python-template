"""Differential test against the Lean reference model (`verification/lean-model`).

The Lean model is the spec made executable, with its laws proved by Lean's kernel. These tests feed
the same generated command sequences to the Python core and to the compiled Lean oracle and require
identical outcomes, line by line. That ties the Python core to the proved model by testing, not by
proof (the Cedar pattern): a pass is evidence on the inputs tried, never a theorem about Python.

The generator is the Rust template's, with the same seed, so all three implementations are compared
on the same 60,000 commands.

The tests skip when the oracle is not built: run `lake build` in `verification/lean-model`.
CI's `lean` job builds it and sets `LEDGER_LEAN_ORACLE`, so there a missing oracle fails the run.
"""

import os
import subprocess
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from ledger.core import (
    Account,
    Amount,
    CloseAccount,
    Command,
    CommandId,
    CommandKind,
    Decision,
    Deposit,
    InsufficientFunds,
    OpenAccount,
    UnexpectedEvent,
    Withdraw,
    decide,
    describe,
    evolve,
)

ROOT = Path(__file__).parents[2]
"""The repository root."""

ORACLE_VARIABLE = "LEDGER_LEAN_ORACLE"
"""Names the oracle binary. When it is set, a missing oracle fails the run instead of skipping."""

DEFAULT_ORACLE = ROOT / "verification/lean-model/.lake/build/bin/ledger-oracle"
"""Where `lake build` puts the oracle."""

SEQUENCES = 2_000
"""How many fresh accounts to run commands against."""

COMMANDS_PER_SEQUENCE = 30
"""Commands per account: long enough to open, fill, drain and close one."""

SEED = 0x9E37_79B9_7F4A_7C15
"""The Rust template's seed, so both cores are compared on the same inputs."""

WORD = 2**64 - 1
"""Mask that keeps the generator's state to 64 bits, as Rust's `u64` does."""

ID_RANGE = 40
"""Command ids come from a small range so retries and id collisions are common."""

SMALL_AMOUNT_RANGE = 200
"""Most amounts are small, so balances return to zero and accounts can close."""

ORACLE_TIMEOUT_SECONDS = 120
"""Generous: the oracle answers 60,000 commands in well under a second."""

Decider = Callable[[Account, Command], Decision]
"""A `decide` function: the real one, or a deliberately broken one."""


class Xorshift:
    """A small deterministic generator, so every run compares the same inputs."""

    def __init__(self, seed: int) -> None:
        self.state: int = seed

    def next(self) -> int:
        """Return the next 64-bit value."""
        self.state ^= (self.state << 13) & WORD
        self.state ^= self.state >> 7
        self.state ^= (self.state << 17) & WORD
        return self.state

    def below(self, bound: int) -> int:
        """Return a value in `0..bound`."""
        return self.next() % bound


def _amount(random: Xorshift) -> Amount:
    """Amounts that hit the edges: zero, small, and near the top of the range."""
    match random.below(4):
        case 0:
            return Amount(0)
        case 1:
            return Amount(WORD - random.below(3))
        case _:
            return Amount(random.below(SMALL_AMOUNT_RANGE))


def _command(random: Xorshift) -> Command:
    choice = random.below(10)
    kind: CommandKind
    if choice == 0:
        kind = OpenAccount()
    elif choice == 1:
        kind = CloseAccount()
    elif choice <= 5:
        kind = Deposit(_amount(random))
    else:
        kind = Withdraw(_amount(random))
    return Command(CommandId(random.below(ID_RANGE)), kind)


def generated_sequences() -> Iterator[list[Command]]:
    """Yield `SEQUENCES` command lists, each meant for a fresh account."""
    random = Xorshift(SEED)
    for _ in range(SEQUENCES):
        yield [_command(random) for _ in range(COMMANDS_PER_SEQUENCE)]


def render(command: Command) -> str:
    """Spell a command the way the scenario files and the oracle do."""
    match command.kind:
        case OpenAccount():
            verb = "open"
        case Deposit(amount):
            verb = f"deposit {amount}"
        case Withdraw(amount):
            verb = f"withdraw {amount}"
        case CloseAccount():
            verb = "close"
    return f"{command.id} {verb}"


def run_python(sequences: list[list[Command]], decider: Decider) -> list[str]:
    """Run each sequence on a fresh account and spell every outcome."""
    outcomes: list[str] = []
    for sequence in sequences:
        account = Account()
        for command in sequence:
            decision = decider(account, command)
            outcomes.append(describe(decision))
            for event in decision if isinstance(decision, tuple) else ():
                evolved = evolve(account, event)
                assert not isinstance(evolved, UnexpectedEvent), (
                    "decide only emits replayable events"
                )
                account = evolved
    return outcomes


def run_oracle(oracle: Path, sequences: list[list[Command]]) -> list[str]:
    """Run each sequence through the Lean oracle, starting a fresh account for each."""
    lines: list[str] = []
    for sequence in sequences:
        lines.append("reset")
        lines.extend(render(command) for command in sequence)
    finished = subprocess.run(  # noqa: S603 -- runs the oracle this repository builds, on generated input
        [oracle],
        input="\n".join(lines) + "\n",
        capture_output=True,
        text=True,
        check=True,
        timeout=ORACLE_TIMEOUT_SECONDS,
    )
    return finished.stdout.splitlines()


def first_disagreement(
    sequences: list[list[Command]], python: list[str], lean: list[str]
) -> str | None:
    """Describe the first command on which the two outcome lists differ, or return `None`."""
    commands = [render(command) for sequence in sequences for command in sequence]
    if len(python) != len(lean):
        return f"Python answered {len(python)} commands, Lean {len(lean)}"
    for index, (ours, theirs) in enumerate(zip(python, lean, strict=True)):
        if ours != theirs:
            return f"command {index} `{commands[index]}`: Python says {ours!r}, Lean {theirs!r}"
    return None


@pytest.fixture(scope="module")
def oracle() -> Path:
    """The compiled Lean oracle; skips the test when it is not built and CI didn't ask for it."""
    configured = os.environ.get(ORACLE_VARIABLE)
    path = Path(configured) if configured else DEFAULT_ORACLE
    if path.is_file():
        return path
    if configured:
        pytest.fail(f"{ORACLE_VARIABLE}={configured} does not exist; run `lake build` first")
    pytest.skip("the Lean oracle is not built (cd verification/lean-model && lake build)")


@pytest.fixture(scope="module")
def sequences() -> list[list[Command]]:
    """The generated inputs, shared by the tests in this module."""
    return list(generated_sequences())


def test_python_core_agrees_with_the_lean_model(
    oracle: Path, sequences: list[list[Command]]
) -> None:
    python = run_python(sequences, decide)
    lean = run_oracle(oracle, sequences)
    assert first_disagreement(sequences, python, lean) is None


def _decide_rejecting_a_full_withdrawal(account: Account, command: Command) -> Decision:
    """`decide` with a deliberate bug: withdrawing exactly the whole balance is refused."""
    balance = account.balance()
    fresh = not account.has_applied(command.id)
    match command.kind:
        case Withdraw(amount) if fresh and not balance.is_zero() and amount == balance:
            return InsufficientFunds(balance=balance, requested=amount)
        case _:
            return decide(account, command)


def test_the_differential_test_catches_a_core_that_refuses_a_full_withdrawal(
    oracle: Path, sequences: list[list[Command]]
) -> None:
    python = run_python(sequences, _decide_rejecting_a_full_withdrawal)
    lean = run_oracle(oracle, sequences)
    assert first_disagreement(sequences, python, lean) is not None


def _scenario_lines(path: Path) -> Iterator[tuple[str, str]]:
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if line and not line.startswith("#"):
            command, expected = line.split("=>")
            yield command.strip(), expected.strip()


SCENARIOS = sorted((ROOT / "contracts" / "ledger").glob("*.scenario"))
"""The human-owned acceptance scenarios, which the proved model must pass too."""


@pytest.mark.parametrize("path", SCENARIOS, ids=[path.name for path in SCENARIOS])
def test_the_lean_model_passes_every_ledger_scenario(oracle: Path, path: Path) -> None:
    pairs = list(_scenario_lines(path))
    finished = subprocess.run(  # noqa: S603 -- runs the oracle this repository builds, on a contract file
        [oracle],
        input="".join(f"{command}\n" for command, _ in pairs),
        capture_output=True,
        text=True,
        check=True,
        timeout=ORACLE_TIMEOUT_SECONDS,
    )
    assert finished.stdout.splitlines() == [expected for _, expected in pairs]

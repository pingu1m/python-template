"""Property tests: the invariants in `specs/ledger.md`, checked over generated inputs.

These are sampled evidence, not proofs: Hypothesis found no counterexample in the examples tried.
The per-command laws live in `tests/laws.py`, where CrossHair also searches them symbolically. The
history invariants are `ledger.core.invariants` predicates, which `replay-check` runs on real data.
"""

from hypothesis import given
from hypothesis import strategies as st

from ledger.core import Command, decide, replay
from ledger.core.invariants import conserves_value, nothing_follows_a_close
from tests import laws
from tests.strategies import balance_and_amount, histories, run

STATUS_TAGS = st.integers(0, 2)
"""Unopened, open or closed, as `tests/laws.py` numbers them."""

KIND_TAGS = st.integers(0, 3)
"""Open, deposit, withdraw or close, as `tests/laws.py` numbers them."""


@given(histories())
def test_replaying_the_log_reproduces_the_state(commands: list[Command]) -> None:
    account, log = run(commands)
    assert replay(log) == account


@given(histories())
def test_balance_is_deposits_minus_withdrawals(commands: list[Command]) -> None:
    account, log = run(commands)
    assert conserves_value(account, log)


@given(histories())
def test_retrying_an_applied_command_is_a_no_op(commands: list[Command]) -> None:
    account, log = run(commands)
    applied = {event.at for event in log}
    for command in commands:
        if command.id in applied:
            assert decide(account, command) == ()


@given(histories())
def test_nothing_follows_a_close(commands: list[Command]) -> None:
    _, log = run(commands)
    assert nothing_follows_a_close(log)


@given(balance_and_amount())
def test_withdraw_conserves_value(case: tuple[int, int]) -> None:
    laws.withdraw_conserves_value(*case)


@given(balance_and_amount())
def test_deposit_conserves_value(case: tuple[int, int]) -> None:
    laws.deposit_conserves_value(*case)


@given(STATUS_TAGS, balance_and_amount(), KIND_TAGS)
def test_decide_matches_the_spec(status_tag: int, case: tuple[int, int], kind_tag: int) -> None:
    balance, amount = case
    laws.decide_matches_the_spec(status_tag, balance, kind_tag, amount)


@given(STATUS_TAGS, balance_and_amount(), KIND_TAGS)
def test_accepted_events_always_replay(
    status_tag: int, case: tuple[int, int], kind_tag: int
) -> None:
    balance, amount = case
    laws.accepted_events_always_replay(status_tag, balance, kind_tag, amount)

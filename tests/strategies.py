"""Hypothesis generators for the ledger, shared by the property and simulation tests."""

from hypothesis import strategies as st

from ledger.core import (
    MAX_MINOR_UNITS,
    Account,
    Amount,
    CloseAccount,
    Command,
    CommandId,
    CommandKind,
    Deposit,
    Event,
    OpenAccount,
    Withdraw,
    decide,
    evolve,
)

small_amounts = st.integers(0, 1_000).map(Amount)
any_amounts = st.integers(0, MAX_MINOR_UNITS).map(Amount)


def command_kinds(
    amounts: st.SearchStrategy[Amount] = small_amounts,
) -> st.SearchStrategy[CommandKind]:
    """Commands weighted towards money moves, as real histories are."""
    return st.one_of(
        st.just(OpenAccount()),
        amounts.map(Deposit),
        amounts.map(Deposit),
        amounts.map(Withdraw),
        amounts.map(Withdraw),
        st.just(CloseAccount()),
    )


def histories() -> st.SearchStrategy[list[Command]]:
    """Command sequences with fresh, increasing ids."""
    return st.lists(command_kinds(), max_size=60).map(
        lambda kinds: [Command(CommandId(index), kind) for index, kind in enumerate(kinds, 1)]
    )


@st.composite
def balance_and_amount(draw: st.DrawFn) -> tuple[int, int]:
    """A balance and an amount, the amount drawn often right at the edges the balance sets.

    Random amounts almost never equal a random balance, so withdrawing exactly the balance and
    depositing up to the maximum get their own share of examples.
    """
    balance = draw(st.integers(0, MAX_MINOR_UNITS))
    near = st.integers(max(0, balance - 2), min(MAX_MINOR_UNITS, balance + 2))
    complement = st.integers(max(0, MAX_MINOR_UNITS - balance - 2), MAX_MINOR_UNITS - balance)
    return balance, draw(st.one_of(near, complement, st.integers(0, MAX_MINOR_UNITS)))


def run(commands: list[Command]) -> tuple[Account, list[Event]]:
    """Run every command through `decide` and `evolve`; return the final state and the log."""
    account = Account()
    log: list[Event] = []
    for command in commands:
        decision = decide(account, command)
        if not isinstance(decision, tuple):
            continue
        for event in decision:
            evolved = evolve(account, event)
            assert isinstance(evolved, Account), "decide only emits replayable events"
            account = evolved
        log.extend(decision)
    return account, log

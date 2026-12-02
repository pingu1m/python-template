"""The per-command laws of `specs/ledger.md`, written once and checked two ways.

- `tests/core/test_properties.py` samples them with Hypothesis on every run of the gate.
- CrossHair searches them symbolically in CI (`crosshair check --analysis_kind=asserts`): the
  leading `assert`s are preconditions, every later `assert` is a postcondition to break. A clean
  CrossHair run means no counterexample was found in the time box; it is not a proof.
"""

from ledger.core import (
    MAX_MINOR_UNITS,
    AccountClosed,
    AccountOpened,
    AlreadyClosed,
    AlreadyOpen,
    Amount,
    BalanceOverflow,
    CloseAccount,
    Closed,
    Command,
    CommandId,
    CommandKind,
    Deposit,
    Deposited,
    DomainError,
    Event,
    InsufficientFunds,
    NonZeroBalance,
    NotOpen,
    Open,
    OpenAccount,
    Status,
    Unopened,
    Withdraw,
    Withdrew,
    ZeroAmount,
    decide_status,
    evolve_status,
)


def withdraw_conserves_value(balance: int, requested: int) -> None:
    """An accepted withdrawal lowers the balance by exactly the amount."""
    assert 0 <= balance <= MAX_MINOR_UNITS
    assert 0 <= requested <= MAX_MINOR_UNITS
    status = Open(Amount(balance))
    outcome = decide_status(status, Command(CommandId(1), Withdraw(Amount(requested))))
    if isinstance(outcome, Withdrew):
        assert evolve_status(status, outcome) == Open(Amount(balance - requested))


def deposit_conserves_value(balance: int, added: int) -> None:
    """An accepted deposit raises the balance by exactly the amount."""
    assert 0 <= balance <= MAX_MINOR_UNITS
    assert 0 <= added <= MAX_MINOR_UNITS
    status = Open(Amount(balance))
    outcome = decide_status(status, Command(CommandId(1), Deposit(Amount(added))))
    if isinstance(outcome, Deposited):
        assert evolve_status(status, outcome) == Open(Amount(balance + added))


def decide_matches_the_spec(status_tag: int, balance: int, kind_tag: int, amount: int) -> None:
    """For every status and command, the rules give exactly the outcome in the contract table."""
    assert 0 <= status_tag <= 2
    assert 0 <= kind_tag <= 3
    assert 0 <= balance <= MAX_MINOR_UNITS
    assert 0 <= amount <= MAX_MINOR_UNITS
    status = _status(status_tag, balance)
    command = Command(CommandId(1), _kind(kind_tag, Amount(amount)))
    assert decide_status(status, command) == expected(status, command)


def accepted_events_always_replay(
    status_tag: int, balance: int, kind_tag: int, amount: int
) -> None:
    """Every event the rules accept can be applied to the status it was decided on."""
    assert 0 <= status_tag <= 2
    assert 0 <= kind_tag <= 3
    assert 0 <= balance <= MAX_MINOR_UNITS
    assert 0 <= amount <= MAX_MINOR_UNITS
    status = _status(status_tag, balance)
    outcome = decide_status(status, Command(CommandId(1), _kind(kind_tag, Amount(amount))))
    if not isinstance(outcome, DomainError):
        assert evolve_status(status, outcome) is not None


def expected(status: Status, command: Command) -> Event | DomainError:
    """The contract table in `specs/ledger.md`, transcribed with plain integer arithmetic."""
    at, kind = command.id, command.kind
    if isinstance(status, Closed):
        return AlreadyClosed()
    if isinstance(status, Unopened):
        return AccountOpened(at) if isinstance(kind, OpenAccount) else NotOpen()
    return _expected_when_open(status.balance, command)


def _expected_when_open(balance: Amount, command: Command) -> Event | DomainError:
    at, kind = command.id, command.kind
    if isinstance(kind, OpenAccount):
        return AlreadyOpen()
    if isinstance(kind, CloseAccount):
        return AccountClosed(at) if balance.minor_units == 0 else NonZeroBalance(balance)
    if kind.amount.minor_units == 0:
        return ZeroAmount()
    if isinstance(kind, Deposit):
        fits = balance.minor_units + kind.amount.minor_units <= MAX_MINOR_UNITS
        return Deposited(at, kind.amount) if fits else BalanceOverflow()
    if kind.amount.minor_units <= balance.minor_units:
        return Withdrew(at, kind.amount)
    return InsufficientFunds(balance=balance, requested=kind.amount)


def _status(tag: int, balance: int) -> Status:
    return (Unopened(), Open(Amount(balance)), Closed())[tag]


def _kind(tag: int, amount: Amount) -> CommandKind:
    return (OpenAccount(), Deposit(amount), Withdraw(amount), CloseAccount())[tag]

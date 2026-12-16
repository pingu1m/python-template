"""Unit tests for the rules: one per rejection path, plus the replay corner cases."""

import pytest

from ledger.core import (
    MAX_MINOR_UNITS,
    Account,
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
    Event,
    InsufficientFunds,
    NonZeroBalance,
    NotOpen,
    Open,
    OpenAccount,
    UnexpectedEvent,
    Withdraw,
    Withdrew,
    ZeroAmount,
    decide,
    describe,
    evolve,
    evolve_status,
    replay,
)


def command(number: int, kind: CommandKind) -> Command:
    return Command(CommandId(number), kind)


def open_with(balance: int) -> Account:
    """An open account holding `balance`, built from real events (opened by command 1)."""
    events: list[Event] = [AccountOpened(CommandId(1))]
    if balance:
        events.append(Deposited(CommandId(2), Amount(balance)))
    account = replay(events)
    assert isinstance(account, Account)
    return account


def test_amounts_outside_the_range_cannot_be_built() -> None:
    with pytest.raises(ValueError, match=r"^amount out of range"):
        _ = Amount(-1)
    with pytest.raises(ValueError, match=r"^amount out of range"):
        _ = Amount(MAX_MINOR_UNITS + 1)


def test_a_bool_is_not_an_amount() -> None:
    with pytest.raises(TypeError, match=r"^amount must be an int, not bool"):
        _ = Amount(minor_units=True)


def test_command_ids_outside_the_range_cannot_be_built() -> None:
    with pytest.raises(ValueError, match=r"^command id out of range"):
        _ = CommandId(-1)
    with pytest.raises(ValueError, match=r"^command id out of range"):
        _ = CommandId(MAX_MINOR_UNITS + 1)
    with pytest.raises(TypeError, match=r"^command id must be an int, not bool"):
        _ = CommandId(number=True)
    assert str(CommandId(MAX_MINOR_UNITS)) == str(MAX_MINOR_UNITS)


def test_amount_arithmetic_is_checked() -> None:
    assert Amount(5).checked_sub(Amount(6)) is None
    assert Amount(7).checked_sub(Amount(7)) == Amount(0)
    assert Amount(MAX_MINOR_UNITS).checked_add(Amount(1)) is None
    assert Amount(MAX_MINOR_UNITS - 1).checked_add(Amount(1)) == Amount(MAX_MINOR_UNITS)


def test_every_rejection_has_its_code() -> None:
    cases = [
        (Account(), command(1, Deposit(Amount(1))), NotOpen()),
        (open_with(0), command(3, OpenAccount()), AlreadyOpen()),
        (open_with(0), command(3, Deposit(Amount(0))), ZeroAmount()),
        (open_with(0), command(3, Withdraw(Amount(0))), ZeroAmount()),
        (open_with(MAX_MINOR_UNITS), command(3, Deposit(Amount(1))), BalanceOverflow()),
        (
            open_with(10),
            command(3, Withdraw(Amount(11))),
            InsufficientFunds(Amount(10), Amount(11)),
        ),
        (open_with(10), command(3, CloseAccount()), NonZeroBalance(Amount(10))),
    ]
    for account, request, error in cases:
        assert decide(account, request) == error


def test_withdrawing_exactly_the_balance_is_allowed() -> None:
    assert decide(open_with(10), command(3, Withdraw(Amount(10)))) == (
        Withdrew(CommandId(3), Amount(10)),
    )


def test_an_applied_command_id_is_a_no_op() -> None:
    assert decide(open_with(10), command(2, Deposit(Amount(5)))) == ()


def test_a_lower_id_that_was_never_applied_is_still_decided() -> None:
    # Spec version 2: another client's command 5 landed first; 4 is not a retry.
    account = evolve(open_with(10), Deposited(CommandId(5), Amount(1)))
    assert isinstance(account, Account)
    assert decide(account, command(4, Deposit(Amount(3)))) == (Deposited(CommandId(4), Amount(3)),)


def test_a_closed_account_rejects_everything() -> None:
    closed = evolve(open_with(0), AccountClosed(CommandId(3)))
    assert isinstance(closed, Account)
    assert closed.status == Closed()
    assert closed.balance() == Amount(0)
    for kind in [OpenAccount(), Deposit(Amount(1)), Withdraw(Amount(1)), CloseAccount()]:
        assert decide(closed, command(4, kind)) == AlreadyClosed()


def test_a_close_event_with_money_left_is_corrupt_history() -> None:
    assert evolve_status(Open(Amount(5)), AccountClosed(CommandId(9))) is None
    assert evolve_status(Open(Amount(0)), AccountClosed(CommandId(9))) == Closed()


def test_a_stored_deposit_that_overflows_is_corrupt_history() -> None:
    assert evolve_status(Open(Amount(MAX_MINOR_UNITS)), Deposited(CommandId(9), Amount(1))) is None


def test_describe_spells_every_outcome() -> None:
    events = (AccountOpened(CommandId(1)), Deposited(CommandId(2), Amount(5)))
    assert describe(events) == "opened, deposited 5"
    assert describe(()) == "no-op"
    assert describe(NotOpen()) == "error not-open"


def test_evolve_rejects_an_event_whose_command_was_already_applied() -> None:
    event = Deposited(CommandId(1), Amount(5))
    assert evolve(open_with(0), event) == UnexpectedEvent(event)


def test_replay_stops_at_the_first_impossible_event() -> None:
    bad = Withdrew(CommandId(2), Amount(1))
    assert replay([AccountOpened(CommandId(1)), bad]) == UnexpectedEvent(bad)

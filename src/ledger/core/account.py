"""The account state machine: `decide`, `evolve` and `replay`.

An `Account` is two parts with different jobs, kept apart on purpose:

- its `Status`: the small business state the rules read (unopened, open with a balance, closed).
  `decide_status` and `evolve_status` work on it alone, so they can be checked exhaustively.
- its `applied` set: which commands already produced events. That is idempotency bookkeeping,
  checked by property tests and the shell's concurrency simulation.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import final

from ledger.core.command import (
    CloseAccount,
    Command,
    CommandId,
    Deposit,
    OpenAccount,
    Withdraw,
)
from ledger.core.errors import (
    AlreadyClosed,
    AlreadyOpen,
    BalanceOverflow,
    DomainError,
    InsufficientFunds,
    NonZeroBalance,
    NotOpen,
    ReplayError,
    UnexpectedEvent,
    ZeroAmount,
)
from ledger.core.event import AccountClosed, AccountOpened, Deposited, Event, Withdrew
from ledger.core.money import ZERO, Amount


@final
@dataclass(frozen=True, slots=True)
class Unopened:
    """No `AccountOpened` event yet."""


@final
@dataclass(frozen=True, slots=True)
class Open:
    """Open, with its current balance."""

    balance: Amount


@final
@dataclass(frozen=True, slots=True)
class Closed:
    """Closed for good."""


Status = Unopened | Open | Closed
"""The business state the rules depend on. A balance exists only while the account is open."""


@final
@dataclass(frozen=True, slots=True)
class Account:
    """One account: its business status plus the ids of the commands already applied to it."""

    status: Status = Unopened()
    applied: frozenset[CommandId] = frozenset()

    def balance(self) -> Amount:
        """Return the balance; unopened and closed accounts hold zero."""
        match self.status:
            case Open(balance):
                return balance
            case Unopened() | Closed():
                return ZERO

    def has_applied(self, command_id: CommandId) -> bool:
        """Return whether the command with this id already produced events."""
        return command_id in self.applied


Decision = tuple[Event, ...] | DomainError
"""What `decide` returns: the events to record (none for a retry), or why the command is refused."""


def decide(account: Account, command: Command) -> Decision:
    """Decide which events `command` produces, without changing anything.

    A command whose id already produced events returns no events, so retries are safe. A rejected
    command returns its error and is not recorded, so a retry decides again.
    """
    if account.has_applied(command.id):
        return ()
    outcome = decide_status(account.status, command)
    return (outcome,) if isinstance(outcome, Event) else outcome


def decide_status(status: Status, request: Command) -> Event | DomainError:
    """Return the one event a fresh command produces in this status, or why it can't."""
    at = request.id
    match status:
        case Unopened():
            return AccountOpened(at) if isinstance(request.kind, OpenAccount) else NotOpen()
        case Closed():
            return AlreadyClosed()
        case Open(balance):
            return _decide_open(balance, request)


def _decide_open(balance: Amount, request: Command) -> Event | DomainError:
    at = request.id
    match request.kind:
        case OpenAccount():
            return AlreadyOpen()
        case Deposit(amount):
            return _decide_deposit(balance, amount) or Deposited(at, amount)
        case Withdraw(amount):
            return _decide_withdraw(balance, amount) or Withdrew(at, amount)
        case CloseAccount():
            return AccountClosed(at) if balance.is_zero() else NonZeroBalance(balance)


def _decide_deposit(balance: Amount, added: Amount) -> DomainError | None:
    if added.is_zero():
        return ZeroAmount()
    if balance.checked_add(added) is None:
        return BalanceOverflow()
    return None


def _decide_withdraw(balance: Amount, requested: Amount) -> DomainError | None:
    if requested.is_zero():
        return ZeroAmount()
    if balance.checked_sub(requested) is None:
        return InsufficientFunds(balance=balance, requested=requested)
    return None


def evolve(account: Account, event: Event) -> Account | ReplayError:
    """Fold one event into the account.

    Returns `UnexpectedEvent` when the event cannot follow the current state or its command was
    already applied, which means the stored history is corrupt.
    """
    if account.has_applied(event.at):
        return UnexpectedEvent(event)
    status = evolve_status(account.status, event)
    if status is None:
        return UnexpectedEvent(event)
    return Account(status, account.applied | {event.at})


def evolve_status(status: Status, fact: Event) -> Status | None:
    """Return the status after one event, or `None` when the event is impossible here."""
    match status, fact:
        case Unopened(), AccountOpened():
            return Open(ZERO)
        case Open(balance), Deposited(_, amount):
            total = balance.checked_add(amount)
            return None if total is None else Open(total)
        case Open(balance), Withdrew(_, amount):
            rest = balance.checked_sub(amount)
            return None if rest is None else Open(rest)
        case Open(balance), AccountClosed() if balance.is_zero():
            return Closed()
        case _:  # pragma: no mutate -- an equivalent mutant: falling off the end also returns None
            return None


def replay(events: Iterable[Event]) -> Account | ReplayError:
    """Fold a whole history, oldest event first, into an account; stop at the first bad event."""
    account = Account()
    for event in events:
        evolved = evolve(account, event)
        if isinstance(evolved, UnexpectedEvent):
            return evolved
        account = evolved
    return account

"""Errors as values: why a command was rejected, or why a history cannot be replayed.

Nothing in the core raises for a business outcome. `decide` returns one of these, and the caller
must handle it because the type checker sees the union.
"""

from dataclasses import dataclass
from typing import ClassVar, final

from ledger.core.event import Event
from ledger.core.money import Amount


@final
@dataclass(frozen=True, slots=True)
class AlreadyOpen:
    """The account is already open."""

    code: ClassVar[str] = "already-open"


@final
@dataclass(frozen=True, slots=True)
class NotOpen:
    """The account has not been opened yet."""

    code: ClassVar[str] = "not-open"


@final
@dataclass(frozen=True, slots=True)
class AlreadyClosed:
    """The account is closed and accepts no further changes."""

    code: ClassVar[str] = "account-closed"


@final
@dataclass(frozen=True, slots=True)
class ZeroAmount:
    """Deposits and withdrawals must move a non-zero amount."""

    code: ClassVar[str] = "zero-amount"


@final
@dataclass(frozen=True, slots=True)
class InsufficientFunds:
    """The withdrawal would take the balance below zero."""

    code: ClassVar[str] = "insufficient-funds"

    balance: Amount
    requested: Amount


@final
@dataclass(frozen=True, slots=True)
class BalanceOverflow:
    """The deposit would make the balance larger than the largest amount."""

    code: ClassVar[str] = "balance-overflow"


@final
@dataclass(frozen=True, slots=True)
class NonZeroBalance:
    """Only an account with a zero balance can be closed."""

    code: ClassVar[str] = "non-zero-balance"

    balance: Amount


DomainError = (
    AlreadyOpen
    | NotOpen
    | AlreadyClosed
    | ZeroAmount
    | InsufficientFunds
    | BalanceOverflow
    | NonZeroBalance
)
"""Why a command was rejected. A rejected command produces no events.

Each variant's `code` is part of the public contract (`contracts/ledger/*.scenario` uses them).
Add codes; never rename or reuse one.
"""


@final
@dataclass(frozen=True, slots=True)
class UnexpectedEvent:
    """A stored event cannot follow the state reached so far, so the event log is corrupt.

    `decide` never produces such a history.
    """

    event: Event


ReplayError = UnexpectedEvent
"""Why a stored history cannot be folded into an account."""

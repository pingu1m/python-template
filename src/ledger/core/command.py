"""Commands: requests to change an account."""

from dataclasses import dataclass
from typing import final, override

from ledger.core.money import Amount, require_unsigned64


@final
@dataclass(frozen=True, slots=True, order=True)
class CommandId:
    """A client-chosen idempotency key: unique per account, but need not arrive in order.

    The range is `0..=MAX_MINOR_UNITS` (Rust's `u64`), the ids the stored format reads back.

    Raises:
        TypeError: when `number` is not exactly an `int`.
        ValueError: when `number` is outside `0..=MAX_MINOR_UNITS`.
    """

    number: int

    def __post_init__(self) -> None:
        require_unsigned64(self.number, "command id")

    @override
    def __str__(self) -> str:
        return str(self.number)


@final
@dataclass(frozen=True, slots=True)
class OpenAccount:
    """Open the account with a zero balance."""


@final
@dataclass(frozen=True, slots=True)
class Deposit:
    """Add money to an open account."""

    amount: Amount


@final
@dataclass(frozen=True, slots=True)
class Withdraw:
    """Take money out of an open account, never below zero."""

    amount: Amount


@final
@dataclass(frozen=True, slots=True)
class CloseAccount:
    """Close an open account whose balance is zero."""


CommandKind = OpenAccount | Deposit | Withdraw | CloseAccount
"""What a command asks the account to do."""


@final
@dataclass(frozen=True, slots=True)
class Command:
    """A request to change an account, tagged with its idempotency key."""

    id: CommandId
    kind: CommandKind

"""Commands: requests to change an account."""

from dataclasses import dataclass
from typing import NewType, final

from ledger.core.money import Amount

CommandId = NewType("CommandId", int)
"""A client-chosen idempotency key. Ids are unique per account but need not arrive in order."""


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

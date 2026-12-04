"""Events: facts that happened to an account. The event log is the source of truth.

Every event carries the id of the command that caused it, so replaying the history also restores
which commands were already processed.
"""

from dataclasses import dataclass
from typing import final

from ledger.core.command import CommandId
from ledger.core.money import Amount


@final
@dataclass(frozen=True, slots=True)
class AccountOpened:
    """The account was opened with a zero balance."""

    at: CommandId


@final
@dataclass(frozen=True, slots=True)
class Deposited:
    """Money was added."""

    at: CommandId
    amount: Amount


@final
@dataclass(frozen=True, slots=True)
class Withdrew:
    """Money was taken out."""

    at: CommandId
    amount: Amount


@final
@dataclass(frozen=True, slots=True)
class AccountClosed:
    """The account was closed; it accepts no further changes."""

    at: CommandId


Event = AccountOpened | Deposited | Withdrew | AccountClosed
"""A fact recorded in the account's history."""

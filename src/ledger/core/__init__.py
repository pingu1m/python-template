"""The pure decision core of the example ledger: commands in, events out, state folded from events.

Nothing here does I/O, reads a clock or draws random numbers. Import Linter enforces that (the
`.importlinter` contracts), so the core is checked by calling functions, with nothing to fake.

The shape is the decider pattern:

- `decide` turns the current `Account` and a `Command` into events or a `DomainError`.
- `evolve` folds one `Event` into the `Account`; `replay` folds a whole history.
- `project` and `catch_up` fold the same events into a read model, `AccountSummary`.
- `encode` and `upcast` turn events into their stored form and back, for every stored version.
- `violated_invariants` re-checks the spec's invariants on a recorded history.

Replace the ledger with your own domain but keep that shape (the `decider-core` skill in
`.claude/skills/` scaffolds it).
"""

from ledger.core.account import (
    Account,
    Closed,
    Decision,
    Open,
    Status,
    Unopened,
    decide,
    decide_status,
    evolve,
    evolve_status,
    replay,
)
from ledger.core.command import (
    CloseAccount,
    Command,
    CommandId,
    CommandKind,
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
from ledger.core.invariants import violated_invariants
from ledger.core.money import MAX_MINOR_UNITS, ZERO, Amount
from ledger.core.outcome import describe
from ledger.core.summary import AccountSummary, catch_up, project
from ledger.core.upcast import CURRENT_VERSION, StoredEvent, UnreadableEvent, encode, upcast

__all__ = [
    "CURRENT_VERSION",
    "MAX_MINOR_UNITS",
    "ZERO",
    "Account",
    "AccountClosed",
    "AccountOpened",
    "AccountSummary",
    "AlreadyClosed",
    "AlreadyOpen",
    "Amount",
    "BalanceOverflow",
    "CloseAccount",
    "Closed",
    "Command",
    "CommandId",
    "CommandKind",
    "Decision",
    "Deposit",
    "Deposited",
    "DomainError",
    "Event",
    "InsufficientFunds",
    "NonZeroBalance",
    "NotOpen",
    "Open",
    "OpenAccount",
    "ReplayError",
    "Status",
    "StoredEvent",
    "UnexpectedEvent",
    "Unopened",
    "UnreadableEvent",
    "Withdraw",
    "Withdrew",
    "ZeroAmount",
    "catch_up",
    "decide",
    "decide_status",
    "describe",
    "encode",
    "evolve",
    "evolve_status",
    "project",
    "replay",
    "upcast",
    "violated_invariants",
]

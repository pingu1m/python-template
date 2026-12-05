"""The spec's invariants over a recorded history, as plain predicates.

The property tests and `replay-check` call the same functions, so the check that runs against a
real store is the one the gate runs on generated histories. Every name in `CHECKS` and in
`violated_invariants`'s result is an invariant id from `specs/ledger.md`.
"""

from collections.abc import Callable, Sequence
from typing import Final

from ledger.core.account import Account, Closed, replay
from ledger.core.errors import UnexpectedEvent
from ledger.core.event import AccountClosed, Deposited, Event, Withdrew
from ledger.core.summary import AccountSummary, catch_up

REPLAY_MATCHES: Final = "replay-matches"
"""The id reported when the history does not replay at all; no other check can run then."""


def conserves_value(account: Account, log: Sequence[Event]) -> bool:
    """`conservation`: the balance is accepted deposits minus withdrawals, never below zero."""
    deposited = sum(event.amount.minor_units for event in log if isinstance(event, Deposited))
    withdrawn = sum(event.amount.minor_units for event in log if isinstance(event, Withdrew))
    return withdrawn <= deposited and account.balance().minor_units == deposited - withdrawn


def nothing_follows_a_close(log: Sequence[Event]) -> bool:
    """`closed-is-final`: a close, if there is one, is the last event."""
    closes = [index for index, event in enumerate(log) if isinstance(event, AccountClosed)]
    return closes in ([], [len(log) - 1])


def summary_matches_account(
    summary: AccountSummary, account: Account, log: Sequence[Event]
) -> bool:
    """`projection-matches-replay`: a summary of the whole log agrees with the replayed account."""
    return (
        summary.position == len(log)
        and summary.deposited - summary.withdrawn == account.balance().minor_units
        and summary.closed == isinstance(account.status, Closed)
    )


def stored_summary_agrees(stored: AccountSummary, log: Sequence[Event]) -> bool:
    """A stored summary equals a fresh fold of the events up to its own position.

    A summary that lags the log is not wrong; one that disagrees with the events it claims to
    have folded is.
    """
    within_log = 0 <= stored.position <= len(log)
    return within_log and catch_up(AccountSummary(), log[: stored.position]) == stored


def _projection_holds(
    account: Account, log: Sequence[Event], stored: AccountSummary | None
) -> bool:
    fresh = summary_matches_account(catch_up(AccountSummary(), log), account, log)
    return fresh and (stored is None or stored_summary_agrees(stored, log))


type Check = Callable[[Account, Sequence[Event], AccountSummary | None], bool]
"""One invariant over a replayed account, its log and the stored summary, if there is one."""

CHECKS: Final[tuple[tuple[str, Check], ...]] = (
    ("conservation", lambda account, log, _: conserves_value(account, log)),
    ("closed-is-final", lambda _, log, __: nothing_follows_a_close(log)),
    ("projection-matches-replay", _projection_holds),
)
"""Every invariant checked on a history that replays, by spec id.

`replay` already refuses a history that breaks conservation or a close, so on real data those two
checks agree with it; they stay as a second, independent reading of the same rule.
"""


def violated_invariants(
    log: Sequence[Event], stored: AccountSummary | None = None
) -> tuple[str, ...]:
    """Return the id of every invariant `log` breaks, and check `stored` against it when given."""
    account = replay(log)
    if isinstance(account, UnexpectedEvent):
        return (REPLAY_MATCHES,)
    return tuple(name for name, holds in CHECKS if not holds(account, log, stored))

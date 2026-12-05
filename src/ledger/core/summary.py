"""A read model: an account summary projected from the event log, with its tracking position.

A projection is another fold over the same events, kept apart from the state `decide` reads. Its
`position` is the tracking record: how many events of the log it has already folded. A shell that
stores the summary and its position in one write can restart and resume from that position without
counting an event twice, which is how the `eventsourcing` library makes a materialised view a
deterministic function of the log.
"""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import final

from ledger.core.event import AccountClosed, AccountOpened, Deposited, Event, Withdrew


@final
@dataclass(frozen=True, slots=True)
class AccountSummary:
    """Lifetime totals for one account, and how far into its log they reach.

    The totals are plain minor units, not `Amount`s: a lifetime total may exceed the balance range.
    """

    position: int = 0
    deposited: int = 0
    withdrawn: int = 0
    closed: bool = False


def project(summary: AccountSummary, event: Event) -> AccountSummary:
    """Fold the next event of the log into the summary and advance its position by one."""
    advanced = replace(summary, position=summary.position + 1)
    match event:
        case AccountOpened():
            return advanced
        case Deposited(_, amount):
            return replace(advanced, deposited=summary.deposited + amount.minor_units)
        case Withdrew(_, amount):
            return replace(advanced, withdrawn=summary.withdrawn + amount.minor_units)
        case AccountClosed():
            return replace(advanced, closed=True)


def catch_up(summary: AccountSummary, log: Sequence[Event]) -> AccountSummary:
    """Fold the events of `log` after the summary's position, oldest first.

    Events the summary has already seen are skipped, so delivering the same log again, or resuming
    after a restart, gives the same summary as one uninterrupted pass.
    """
    for event in log[summary.position :]:
        summary = project(summary, event)
    return summary

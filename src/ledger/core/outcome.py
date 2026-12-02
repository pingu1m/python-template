"""The contract vocabulary: how an outcome is spelled in `contracts/ledger/*.scenario`."""

from ledger.core.account import Decision
from ledger.core.event import AccountClosed, AccountOpened, Deposited, Event, Withdrew


def describe(decision: Decision) -> str:
    """Spell a decision the way the scenario files do.

    The spellings are `opened`, `deposited N`, `withdrew N`, `closed`, `no-op` and `error <code>`.
    """
    if not isinstance(decision, tuple):
        return f"error {decision.code}"
    if not decision:
        return "no-op"
    return ", ".join(_describe_event(event) for event in decision)


def _describe_event(event: Event) -> str:
    match event:
        case AccountOpened():
            return "opened"
        case Deposited(_, amount):
            return f"deposited {amount}"
        case Withdrew(_, amount):
            return f"withdrew {amount}"
        case AccountClosed():
            return "closed"

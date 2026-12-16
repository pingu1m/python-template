"""`ledger`: reads one JSON command per line on stdin and prints each outcome on stdout.

Input lines look like `{"id": 1, "command": "open"}` or `{"id": 2, "command": "deposit",
"amount": 100}`. This is the trust boundary: Pydantic parses every line in strict mode, so
`"100"`, `100.0`, `true`, `null`, unknown fields and out-of-range numbers are rejected here and
never reach the core. The history lives in memory; the program shows a thin entrypoint on top of
the shell.
"""

import json
import sys
from collections.abc import Iterable, Iterator
from typing import Annotated, ClassVar, Final, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

from ledger.core import (
    MAX_MINOR_UNITS,
    AlreadyClosed,
    AlreadyOpen,
    Amount,
    BalanceOverflow,
    CloseAccount,
    Command,
    CommandId,
    CommandKind,
    Deposit,
    InsufficientFunds,
    NonZeroBalance,
    NotOpen,
    OpenAccount,
    UnexpectedEvent,
    Withdraw,
    ZeroAmount,
    describe,
)
from ledger.shell import Conflict, EventStore, HandleResult, InMemoryEventStore, handle

type Unsigned64 = Annotated[int, Field(ge=0, le=MAX_MINOR_UNITS)]


class _Request(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(strict=True, extra="forbid", frozen=True)

    id: Unsigned64


class OpenRequest(_Request):
    """`{"id": N, "command": "open"}`."""

    command: Literal["open"]


class DepositRequest(_Request):
    """`{"id": N, "command": "deposit", "amount": N}`."""

    command: Literal["deposit"]
    amount: Unsigned64


class WithdrawRequest(_Request):
    """`{"id": N, "command": "withdraw", "amount": N}`."""

    command: Literal["withdraw"]
    amount: Unsigned64


class CloseRequest(_Request):
    """`{"id": N, "command": "close"}`."""

    command: Literal["close"]


type Request = Annotated[
    OpenRequest | DepositRequest | WithdrawRequest | CloseRequest,
    Field(discriminator="command"),
]

REQUEST: Final = TypeAdapter[OpenRequest | DepositRequest | WithdrawRequest | CloseRequest](Request)
"""Parses one input line; built once because building a validator is the slow part."""


def parse_command(line: str) -> Command | str:
    """Parse one JSON input line into a command, or return why it is not one."""
    try:
        request = REQUEST.validate_json(line)
    except ValidationError as error:
        first = error.errors()[0]
        where = ".".join(str(part) for part in first["loc"]) or "line"
        return f"{where}: {first['msg']}"
    return Command(CommandId(request.id), _kind(request))


def _kind(request: OpenRequest | DepositRequest | WithdrawRequest | CloseRequest) -> CommandKind:
    match request:
        case OpenRequest():
            return OpenAccount()
        case DepositRequest(amount=amount):
            return Deposit(Amount(amount))
        case WithdrawRequest(amount=amount):
            return Withdraw(Amount(amount))
        case CloseRequest():
            return CloseAccount()


def run(lines: Iterable[str], store: EventStore) -> Iterator[str]:
    """Handle each non-blank input line against `store` and yield one JSON outcome per line."""
    for line in lines:
        if not line.strip():
            continue
        command = parse_command(line)
        if isinstance(command, str):
            yield json.dumps({"invalid": command})
        else:
            yield json.dumps({"id": command.id.number, "outcome": _render(handle(store, command))})


def _render(result: HandleResult) -> str:
    match result:
        case Conflict():
            return "conflict"
        case UnexpectedEvent():
            return "corrupt history"
        case (
            tuple()
            | AlreadyOpen()
            | NotOpen()
            | AlreadyClosed()
            | ZeroAmount()
            | InsufficientFunds()
            | BalanceOverflow()
            | NonZeroBalance()
        ):
            return describe(result)


def main() -> None:
    """Run the `ledger` program on stdin and stdout."""
    for output in run(sys.stdin, InMemoryEventStore()):
        _ = sys.stdout.write(output + "\n")

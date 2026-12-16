"""The HTTP shell: command and read endpoints over the same `handle` as the CLI, and `/version`.

`/version` reports the build the service runs.

Handlers hold no business logic: they parse the body (`ledger.http.schemas`), call the shell, and
map each outcome to a status and the core's stable error code. Run it with

    uvicorn --factory ledger.http.app:app_from_environment

which uses PostgreSQL when `LEDGER_DATABASE_URL` is set (apply `migrations/` first) and an
in-memory store otherwise, exports telemetry only when `OTEL_EXPORTER_OTLP_ENDPOINT` is set, and
sends CORS headers only to the browser origins listed in `LEDGER_CORS_ORIGINS`. `/version` answers
`LEDGER_COMMIT` and `LEDGER_TAG`, which `just deploy` sets.
"""

import os
import re
import threading
from collections.abc import Callable, Generator, Mapping
from contextlib import AbstractContextManager, contextmanager
from typing import Annotated, Final, cast, final

import psycopg
from fastapi import FastAPI, Path, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from ledger.core import (
    Amount,
    CloseAccount,
    Closed,
    Command,
    CommandId,
    CommandKind,
    Deposit,
    Open,
    OpenAccount,
    UnexpectedEvent,
    Unopened,
    Withdraw,
    describe,
    replay,
)
from ledger.http import contract
from ledger.http.schemas import (
    AccountStatus,
    AccountView,
    CommandRequest,
    CommandResult,
    ErrorBody,
    VersionView,
)
from ledger.shell import Conflict, EventStore, InMemoryEventStore, telemetry
from ledger.shell.pg_store import PgEventStore, StoredEventUnreadableError
from ledger.shell.telemetry import CommandTelemetry

DATABASE_URL_VARIABLE: Final = "LEDGER_DATABASE_URL"
"""The PostgreSQL connection string; without it the service keeps events in memory."""

CORS_ORIGINS_VARIABLE: Final = "LEDGER_CORS_ORIGINS"
"""Comma-separated exact browser origins allowed to call the API; unset, no CORS headers at all."""

COMMIT_VARIABLE: Final = "LEDGER_COMMIT"
"""The commit the running build came from; `just deploy` sets it."""

TAG_VARIABLE: Final = "LEDGER_TAG"
"""The release tag of the running build; `just deploy` sets it."""

UNKNOWN_COMMIT: Final = "unknown"
"""What `/version` reports as the commit when nobody set `LEDGER_COMMIT` (a dev run)."""

CORS_METHODS: Final = ("GET", "POST")
"""The methods the two endpoints use."""

INVALID_REQUEST: Final = "invalid-request"
"""The code for a body or path the boundary refuses, before any command is decided."""

ACCOUNT_ID: Final = r"^[A-Za-z0-9_-]{1,64}$"
"""Account ids are stream ids: short, URL-safe, no spaces."""

SCHEMA_LABEL: Final = re.compile(r"\[|^(constrained-)?(int|float|str|bool|bytes|none|list|dict)$")
"""A location part naming a Pydantic schema rather than a field or a union tag.

Pydantic adds one for each member of a plain union: `amount` (a constrained int or None) gives
`constrained-int`, a `list[int] | int` field gives `list[int]` and `int`. A domain whose bodies have
no such union never meets one; `test_a_rejection_names_where_and_why` and
`test_a_union_member_label_is_left_out_of_the_location` pin both kinds."""

type StoreOpener = Callable[[str], AbstractContextManager[EventStore]]
"""Opens one account's event store for the length of one request."""

type AccountId = Annotated[str, Path(pattern=ACCOUNT_ID)]
"""The account in the URL."""

ERROR_RESPONSES: Final[dict[int | str, dict[str, object]]] = {
    400: {"model": ErrorBody, "description": "The request is malformed: `invalid-request`."},
    500: {"model": ErrorBody, "description": "`corrupt-history` or `unreadable-event`."},
}
"""Responses every endpoint can give."""


@final
class InMemoryStores:
    """One in-memory store per account, one request at a time so the length check holds."""

    def __init__(self) -> None:
        self._stores: dict[str, InMemoryEventStore] = {}
        self._lock: threading.Lock = threading.Lock()

    @contextmanager
    def __call__(self, account_id: str) -> Generator[EventStore]:
        """Hold the lock and yield the account's store, creating it on first use."""
        with self._lock:
            yield self._stores.setdefault(account_id, InMemoryEventStore())


def postgres_stores(url: str) -> StoreOpener:
    """Open a connection per request and yield the account's `PgEventStore` on it."""

    @contextmanager
    def open_store(account_id: str) -> Generator[EventStore]:
        with psycopg.connect(url, autocommit=True) as connection:
            yield PgEventStore(connection, account_id)

    return open_store


def app_from_environment(environment: Mapping[str, str] | None = None) -> FastAPI:
    """Build the service from environment variables; the entry point for uvicorn's `--factory`."""
    variables = os.environ if environment is None else environment
    _ = telemetry.configure(variables)
    url = variables.get(DATABASE_URL_VARIABLE)
    stores = postgres_stores(url) if url else InMemoryStores()
    version = VersionView(
        commit=variables.get(COMMIT_VARIABLE) or UNKNOWN_COMMIT,
        tag=variables.get(TAG_VARIABLE, ""),
    )
    app = create_app(stores, CommandTelemetry.from_global(), version)
    if origins := cors_origins(variables):
        app.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_methods=CORS_METHODS,
        )
    return app


def cors_origins(variables: Mapping[str, str]) -> list[str]:
    """The browser origins allowed to call the API: the variable's comma-separated entries."""
    entries = variables.get(CORS_ORIGINS_VARIABLE, "").split(",")
    return [entry.strip() for entry in entries if entry.strip()]


def create_app(
    stores: StoreOpener,
    observed: CommandTelemetry,
    version: VersionView | None = None,
) -> FastAPI:
    """Build the FastAPI application over `stores`, recording every command in `observed`.

    `/version` reports `version`: by default an unknown commit and no tag.
    """
    build = version or VersionView(commit=UNKNOWN_COMMIT, tag="")
    app = FastAPI(
        title="ledger",
        version="1",
        summary="An event-sourced bank-account example.",
    )
    app.add_exception_handler(RequestValidationError, _invalid_request)
    app.add_exception_handler(StoredEventUnreadableError, _unreadable_history)

    @app.post(
        "/accounts/{account_id}/commands",
        operation_id="submitCommand",
        summary="Submit a command to an account",
        response_model=CommandResult,
        responses={
            **ERROR_RESPONSES,
            409: {"model": ErrorBody, "description": "Another writer appended first: `conflict`."},
            422: {"model": ErrorBody, "description": "The example's rules refuse the command."},
        },
    )
    def submit_command(account_id: AccountId, body: CommandRequest) -> CommandResult | JSONResponse:
        kind = command_kind(body)
        if kind is None:
            return _error(400, INVALID_REQUEST, f"`amount` is wrong for `{body.command}`")
        command = Command(CommandId(body.id), kind)
        with stores(account_id) as store:
            result = observed.handle(store, account_id, command)
        if isinstance(result, tuple):
            return CommandResult(command_id=body.id, outcome=describe(result))
        if isinstance(result, Conflict):
            return _error(409, telemetry.CONFLICT, "another writer appended first; retry")
        if isinstance(result, UnexpectedEvent):
            return _error(500, telemetry.CORRUPT_HISTORY, "the stored history does not replay")
        return _error(422, result.code, describe(result))

    @app.get(
        "/accounts/{account_id}",
        operation_id="getAccount",
        summary="Read an account's current state",
        response_model=AccountView,
        responses=ERROR_RESPONSES,
    )
    def get_account(account_id: AccountId) -> AccountView | JSONResponse:
        with stores(account_id) as store:
            history = store.load()
        account = replay(history)
        if isinstance(account, UnexpectedEvent):
            return _error(500, telemetry.CORRUPT_HISTORY, "the stored history does not replay")
        return AccountView(
            account_id=account_id,
            status=status_name(account.status),
            balance=account.balance().minor_units,
            version=len(history),
        )

    @app.get(
        "/version",
        operation_id="getVersion",
        summary="Read the build this service runs",
        response_model=VersionView,
    )
    def get_version() -> VersionView:
        return build

    app.openapi_schema = contract.clean(app.openapi())
    return app


def command_kind(body: CommandRequest) -> CommandKind | None:
    """The command `body` asks for, or None when `amount` is missing or not allowed."""
    match body.command, body.amount:
        case "open", None:
            return OpenAccount()
        case "deposit", int(amount):
            return Deposit(Amount(amount))
        case "withdraw", int(amount):
            return Withdraw(Amount(amount))
        case "close", None:
            return CloseAccount()
        case _:  # pragma: no mutate -- an equivalent mutant: falling off the end also returns None
            return None


def status_name(status: Unopened | Open | Closed) -> AccountStatus:
    """The account status as the API spells it."""
    match status:
        case Unopened():
            return "unopened"
        case Open():
            return "open"
        case Closed():
            return "closed"


def _error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(ErrorBody(code=code, message=message).model_dump(), status_code=status)


def _invalid_request(_: Request, error: Exception) -> JSONResponse:
    """Answer the first problem as `where: why`.

    `where` is the source and the path to the field, such as `body.amount`, or `body.hold.fee`
    for a field inside the `hold` variant of a discriminated-union body. Pydantic's own schema
    labels in the location (`constrained-int`, `function-after[...]`) are left out.
    """
    problems = error.errors() if isinstance(error, RequestValidationError) else ()
    if not problems:
        return _error(400, INVALID_REQUEST, "the request is invalid")
    first = cast("dict[str, object]", problems[0])  # pragma: no mutate -- cast is a runtime no-op
    location = cast("tuple[object, ...]", first["loc"])  # pragma: no mutate -- as above
    where = ".".join(str(part) for part in location if not SCHEMA_LABEL.search(str(part)))
    return _error(400, INVALID_REQUEST, f"{where}: {first['msg']}")


def _unreadable_history(_: Request, error: Exception) -> JSONResponse:
    return _error(500, "unreadable-event", str(error))

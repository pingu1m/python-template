"""The HTTP shell end to end through FastAPI's test client, and its generated contract."""

import json
from collections.abc import Generator, Mapping
from contextlib import contextmanager
from pathlib import Path
from typing import Annotated, Literal, cast, override

import pytest
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

from ledger.core import AccountOpened, CommandId, Event, UnreadableEvent
from ledger.http import contract, openapi
from ledger.http.app import (
    InMemoryStores,
    _invalid_request,  # pyright: ignore[reportPrivateUsage] -- called with errors no request makes
    app_from_environment,
    cors_origins,
    create_app,
    postgres_stores,
)
from ledger.shell import EventStore, InMemoryEventStore, telemetry
from ledger.shell.pg_store import PgEventStore, StoredEventUnreadableError
from ledger.shell.telemetry import CommandTelemetry
from tests.shell.test_handler import AlwaysConflicts

CONTRACT = Path(__file__).parents[2] / "contracts" / "api" / "ledger.openapi.json"
"""The committed API contract."""


@pytest.fixture
def client() -> TestClient:
    """A client of the service on fresh in-memory stores."""
    return TestClient(create_app(InMemoryStores(), CommandTelemetry.from_global()))


def submit(client: TestClient, body: object, account: str = "account-1") -> tuple[int, object]:
    """POST one command; return the status and the JSON body."""
    response = client.post(f"/accounts/{account}/commands", json=body)
    return response.status_code, response.json()


def test_a_session_through_the_api(client: TestClient) -> None:
    assert submit(client, {"id": 1, "command": "open"}) == (
        200,
        {"command_id": 1, "outcome": "opened"},
    )
    assert submit(client, {"id": 2, "command": "deposit", "amount": 2**64 - 1}) == (
        200,
        {"command_id": 2, "outcome": f"deposited {2**64 - 1}"},
    )
    assert submit(client, {"id": 2, "command": "deposit", "amount": 2**64 - 1})[1] == {
        "command_id": 2,
        "outcome": "no-op",
    }
    assert submit(client, {"id": 3, "command": "withdraw", "amount": 1})[0] == 200
    response = client.get("/accounts/account-1")
    assert response.status_code == 200
    assert response.json() == {
        "account_id": "account-1",
        "status": "open",
        "balance": 2**64 - 2,
        "version": 3,
    }


def test_accounts_are_separate_streams(client: TestClient) -> None:
    assert submit(client, {"id": 1, "command": "open"}, "a")[0] == 200
    assert client.get("/accounts/b").json() == {
        "account_id": "b",
        "status": "unopened",
        "balance": 0,
        "version": 0,
    }


def test_a_closed_account_reads_as_closed(client: TestClient) -> None:
    _ = submit(client, {"id": 1, "command": "open"})
    assert submit(client, {"id": 2, "command": "close"}) == (
        200,
        {"command_id": 2, "outcome": "closed"},
    )
    assert client.get("/accounts/account-1").json()["status"] == "closed"


def test_a_rule_violation_is_422_with_the_core_code(client: TestClient) -> None:
    assert submit(client, {"id": 1, "command": "withdraw", "amount": 5}) == (
        422,
        {"code": "not-open", "message": "error not-open"},
    )


@pytest.mark.parametrize(
    "body",
    [
        pytest.param({"id": 1, "command": "deposit"}, id="deposit without amount"),
        pytest.param({"id": 1, "command": "withdraw"}, id="withdraw without amount"),
        pytest.param({"id": 1, "command": "open", "amount": 5}, id="open with amount"),
        pytest.param({"id": 1, "command": "close", "amount": 0}, id="close with amount"),
    ],
)
def test_a_misplaced_amount_is_an_invalid_request(client: TestClient, body: object) -> None:
    status, error = submit(client, body)
    assert status == 400
    assert isinstance(error, dict)
    assert error["code"] == "invalid-request"
    message = cast("str", error["message"])
    assert message.startswith("`amount` is wrong for")


@pytest.mark.parametrize(
    "body",
    [
        pytest.param({"id": 1, "command": "deposit", "amount": "5"}, id="string for a number"),
        pytest.param({"id": 1, "command": "deposit", "amount": 5.0}, id="float"),
        pytest.param({"id": 1, "command": "deposit", "amount": True}, id="bool"),
        pytest.param({"id": 1, "command": "deposit", "amount": -1}, id="negative"),
        pytest.param({"id": 1, "command": "deposit", "amount": 2**64}, id="too large"),
        pytest.param({"id": 2**64, "command": "open"}, id="id too large"),
        pytest.param({"id": 1, "command": "transfer"}, id="unknown command"),
        pytest.param({"id": 1, "command": "open", "extra": 1}, id="unknown field"),
        pytest.param({"command": "open"}, id="missing id"),
        pytest.param([1, 2], id="not an object"),
    ],
)
def test_the_boundary_rejects(client: TestClient, body: object) -> None:
    status, error = submit(client, body)
    assert status == 400
    assert isinstance(error, dict)
    assert error["code"] == "invalid-request"


def test_a_rejection_names_where_and_why(client: TestClient) -> None:
    _, error = submit(client, {"id": 1, "command": "deposit", "amount": "5"})
    assert error == {
        "code": "invalid-request",
        "message": "body.amount: Input should be a valid integer",
    }
    _, too_large = submit(client, {"id": 1, "command": "deposit", "amount": 2**64})
    assert too_large == {
        "code": "invalid-request",
        "message": f"body.amount: Value error, must be at most {2**64 - 1}",
    }


def test_a_bad_account_id_is_an_invalid_request(client: TestClient) -> None:
    response = client.get("/accounts/no spaces")
    assert response.status_code == 400
    message = cast("str", response.json()["message"])
    assert message.startswith("path.account_id: String should match pattern")
    assert client.get(f"/accounts/{'a' * 65}").status_code == 400


@contextmanager
def opener(store: EventStore) -> Generator[EventStore]:
    """Yield the one store every account uses."""
    yield store


def test_store_failures_have_their_own_codes() -> None:
    corrupt = InMemoryEventStore([AccountOpened(CommandId(1)), AccountOpened(CommandId(2))])
    telemetry = CommandTelemetry.from_global()
    broken = TestClient(create_app(lambda _: opener(corrupt), telemetry))
    assert submit(broken, {"id": 3, "command": "open"}) == (
        500,
        {"code": "corrupt-history", "message": "the stored history does not replay"},
    )
    assert broken.get("/accounts/a").json()["code"] == "corrupt-history"
    racing = TestClient(create_app(lambda _: opener(AlwaysConflicts()), telemetry))
    assert submit(racing, {"id": 1, "command": "open"}) == (
        409,
        {"code": "conflict", "message": "another writer appended first; retry"},
    )


class UnreadableStore(InMemoryEventStore):
    """A store holding an event version this core can't read."""

    @override
    def load(self) -> tuple[Event, ...]:
        raise StoredEventUnreadableError("account-1", UnreadableEvent("AccountOpened", 9))


def test_an_unreadable_history_is_a_500_with_its_own_code() -> None:
    telemetry_ = CommandTelemetry.from_global()
    client = TestClient(create_app(lambda _: opener(UnreadableStore()), telemetry_))
    expected = {
        "code": "unreadable-event",
        "message": "stream 'account-1': cannot read AccountOpened version 9",
    }
    assert submit(client, {"id": 1, "command": "open"}) == (500, expected)
    response = client.get("/accounts/account-1")
    assert (response.status_code, response.json()) == (500, expected)


def test_an_error_without_details_is_still_an_invalid_request() -> None:
    request = Request({"type": "http"})
    expected = b'{"code":"invalid-request","message":"the request is invalid"}'
    for error in (ValueError("not from validation"), RequestValidationError([])):
        response = _invalid_request(request, error)
        assert (response.status_code, response.body) == (400, expected)


class Hold(BaseModel):
    """One variant of a discriminated-union body, as a booking API might have."""

    kind: Literal["hold"]
    fee: int


class Release(BaseModel):
    """The other variant."""

    kind: Literal["release"]


def test_a_rejection_inside_a_union_body_names_the_variant_and_field() -> None:
    app = FastAPI()
    app.add_exception_handler(RequestValidationError, _invalid_request)

    @app.post("/bookings")
    def book(body: Annotated[Hold | Release, Field(discriminator="kind")]) -> str:
        return body.kind

    response = TestClient(app).post("/bookings", json={"kind": "hold"})
    assert response.json() == {
        "code": "invalid-request",
        "message": "body.hold.fee: Field required",
    }


class Sizes(BaseModel):
    """A body with a plain union of a list and a number, whose members Pydantic labels."""

    sizes: list[int] | int


def test_a_union_member_label_is_left_out_of_the_location() -> None:
    app = FastAPI()
    app.add_exception_handler(RequestValidationError, _invalid_request)

    @app.post("/sizes")
    def sizes(body: Sizes) -> str:
        return str(body.sizes)

    response = TestClient(app).post("/sizes", json={"sizes": "x"})
    assert response.json() == {
        "code": "invalid-request",
        "message": "body.sizes: Input should be a valid list",
    }


def test_the_contract_file_is_current() -> None:
    assert CONTRACT.read_text() == openapi.contract()


def test_the_contract_command_writes_and_checks(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "api.json"
    stale = f"{path} is out of date; run `uv run python -m ledger.http.openapi --write {path}`\n"
    assert openapi.main(["--check", str(path)]) == 1
    assert capsys.readouterr().err == stale
    assert openapi.main(["--write", str(path)]) == 0
    assert openapi.main(["--check", str(path)]) == 0
    _ = path.write_text(path.read_text() + " ")
    assert openapi.main(["--check", str(path)]) == 1
    _ = capsys.readouterr()
    assert openapi.main(["--write"]) == 2
    assert capsys.readouterr().err == openapi.USAGE + "\n"
    assert openapi.main(["--read", str(path)]) == 2


def test_the_served_document_is_the_contract(client: TestClient) -> None:
    served = cast("object", client.get("/openapi.json").json())
    assert json.dumps(served, indent=2, sort_keys=True) + "\n" == openapi.contract()
    document = cast("dict[str, dict[str, dict[str, object]]]", json.loads(openapi.contract()))
    read = cast("dict[str, dict[str, object]]", document["paths"]["/accounts/{account_id}"]["get"])
    assert "422" not in read["responses"]
    assert "HTTPValidationError" not in document["components"]["schemas"]
    assert document["info"]["title"] == "ledger"
    assert document["components"]["schemas"]["Unsigned64"] == {"minimum": 0, "type": "integer"}


def test_contract_cleaning_removes_only_tool_output() -> None:
    document: dict[str, object] = {
        "info": {"title": "kept"},
        "components": {
            "schemas": {"A": {"title": "A", "minimum": 0.0, "maximum": 1.5}, "ValidationError": {}}
        },
        "responses": {
            "200": {"description": "ok"},
            "422": {"$ref": "#/components/schemas/HTTPValidationError"},
        },
        "list": [{"title": "x", "items": [2.0]}],
        "title": {"type": "string"},
    }
    assert contract.clean(document) == {
        "info": {"title": "kept"},
        "components": {"schemas": {"A": {"minimum": 0, "maximum": 1.5}}},
        "responses": {"200": {"description": "ok"}},
        "list": [{"items": [2]}],
        "title": {"type": "string"},
    }
    assert contract.clean({"responses": {"422": {"description": "ours"}}}) == {
        "responses": {"422": {"description": "ours"}}
    }


def test_the_environment_picks_the_store(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OTEL_EXPORTER_OTLP_ENDPOINT", raising=False)
    monkeypatch.delenv("LEDGER_DATABASE_URL", raising=False)
    in_memory = TestClient(app_from_environment())
    assert submit(in_memory, {"id": 1, "command": "open"})[0] == 200
    assert in_memory.get("/accounts/account-1").json()["version"] == 1
    assert TestClient(app_from_environment({})).get("/accounts/account-1").json()["version"] == 0


FRONTEND = "https://app.example.com"
"""A browser origin the CORS tests allow."""


def preflight(client: TestClient, method: str, origin: str = FRONTEND) -> dict[str, str]:
    """Send the browser's CORS preflight for `method` with a JSON body; return the headers."""
    headers = {
        "Origin": origin,
        "Access-Control-Request-Method": method,
        "Access-Control-Request-Headers": "content-type",
    }
    response = client.options("/accounts/account-1/commands", headers=headers)
    return dict(response.headers) if response.status_code == 200 else {}


def test_cors_origins_come_from_the_environment() -> None:
    assert cors_origins({}) == []
    assert cors_origins({"LEDGER_CORS_ORIGINS": ""}) == []
    assert cors_origins({"LEDGER_CORS_ORIGINS": f" {FRONTEND} , ,http://localhost:5173"}) == [
        FRONTEND,
        "http://localhost:5173",
    ]


def test_listed_origins_get_cors_headers_for_both_endpoints() -> None:
    client = TestClient(app_from_environment({"LEDGER_CORS_ORIGINS": FRONTEND}))
    for method in ("GET", "POST"):
        assert preflight(client, method)["access-control-allow-origin"] == FRONTEND
    response = client.get("/accounts/account-1", headers={"Origin": FRONTEND})
    assert response.headers["access-control-allow-origin"] == FRONTEND
    assert preflight(client, "DELETE") == {}
    assert preflight(client, "POST", "https://evil.example.com") == {}


def test_without_listed_origins_no_cors_headers_are_sent() -> None:
    client = TestClient(app_from_environment({}))
    response = client.get("/accounts/account-1", headers={"Origin": FRONTEND})
    assert "access-control-allow-origin" not in response.headers
    assert "access-control-allow-origin" not in preflight(client, "POST")


def test_the_environment_configures_telemetry(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[Mapping[str, str]] = []

    def record(variables: Mapping[str, str]) -> bool:
        seen.append(variables)
        return False

    monkeypatch.setattr(telemetry, "configure", record)
    _ = app_from_environment({"OTEL_SERVICE_NAME": "x"})
    assert seen == [{"OTEL_SERVICE_NAME": "x"}]


def test_postgres_backs_the_api(database_url: str) -> None:
    client = TestClient(app_from_environment({"LEDGER_DATABASE_URL": database_url}))
    assert submit(client, {"id": 1, "command": "open"})[0] == 200
    with postgres_stores(database_url)("account-1") as store:
        assert isinstance(store, PgEventStore)
        assert store.load() == (AccountOpened(CommandId(1)),)
    assert client.get("/accounts/account-1").json()["version"] == 1


def test_version_reports_the_build_deploy_named(client: TestClient) -> None:
    assert client.get("/version").json() == {"commit": "unknown", "tag": ""}
    deployed = TestClient(app_from_environment({"LEDGER_COMMIT": "a" * 40, "LEDGER_TAG": "v1.2.3"}))
    assert deployed.get("/version").json() == {"commit": "a" * 40, "tag": "v1.2.3"}
    assert TestClient(app_from_environment({"LEDGER_COMMIT": ""})).get("/version").json() == {
        "commit": "unknown",
        "tag": "",
    }

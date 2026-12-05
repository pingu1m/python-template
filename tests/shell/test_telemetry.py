"""Telemetry: one span, one count and (unless accepted) one JSON log line per command.

The tests build their own SDK providers with in-memory exporters instead of installing global ones,
so nothing here needs a collector or leaks into other tests.
"""

import io
import json
import logging
import sys
from collections.abc import Generator
from dataclasses import dataclass
from typing import TextIO, cast

import pytest
from opentelemetry import metrics, trace
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import (
    InMemoryMetricReader,
    NumberDataPoint,
    PeriodicExportingMetricReader,
)
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import StatusCode

from ledger.core import (
    AccountOpened,
    Amount,
    CloseAccount,
    Command,
    CommandId,
    Deposit,
    InsufficientFunds,
    OpenAccount,
    UnexpectedEvent,
    Withdraw,
)
from ledger.shell import Conflict, InMemoryEventStore
from ledger.shell.telemetry import (
    CommandTelemetry,
    JsonFormatter,
    build_providers,
    classify,
    command_name,
    configure,
)
from tests.shell.test_handler import AlwaysConflicts


@dataclass
class Recorded:
    """The telemetry under test and where its output lands."""

    telemetry: CommandTelemetry
    spans: InMemorySpanExporter
    metrics: InMemoryMetricReader
    log: io.StringIO

    def log_lines(self) -> list[dict[str, str]]:
        """Every log line, parsed."""
        return [json.loads(line) for line in self.log.getvalue().splitlines()]

    def counts(self) -> dict[tuple[tuple[str, str], ...], int]:
        """`ledger.commands` totals, by their sorted attributes."""
        data = self.metrics.get_metrics_data()
        assert data is not None
        found: dict[tuple[tuple[str, str], ...], int] = {}
        for resource in data.resource_metrics:
            for scope in resource.scope_metrics:
                for metric in scope.metrics:
                    assert metric.name == "ledger.commands"
                    for point in metric.data.data_points:
                        assert isinstance(point, NumberDataPoint)
                        key = tuple(
                            sorted((k, str(v)) for k, v in (point.attributes or {}).items())
                        )
                        found[key] = int(point.value)
        return found


@pytest.fixture
def recorded() -> Generator[Recorded]:
    """`CommandTelemetry` wired to in-memory exporters and a string log."""
    spans = InMemorySpanExporter()
    tracer_provider = TracerProvider()
    tracer_provider.add_span_processor(SimpleSpanProcessor(spans))
    reader = InMemoryMetricReader()
    meter_provider = MeterProvider(metric_readers=[reader])
    log = io.StringIO()
    handler = logging.StreamHandler(log)
    handler.setFormatter(JsonFormatter())
    logger = logging.Logger("ledger-test", logging.INFO)
    logger.addHandler(handler)
    counter = meter_provider.get_meter("ledger").create_counter("ledger.commands")
    telemetry = CommandTelemetry(tracer_provider.get_tracer("ledger"), counter, logger)
    yield Recorded(telemetry, spans, reader, log)
    tracer_provider.shutdown()
    meter_provider.shutdown()


def test_an_accepted_command_is_counted_without_a_log_line(recorded: Recorded) -> None:
    store = InMemoryEventStore()
    result = recorded.telemetry.handle(store, "account-1", Command(CommandId(1), OpenAccount()))
    assert result == (AccountOpened(CommandId(1)),)
    [span] = recorded.spans.get_finished_spans()
    assert span.name == "ledger.command"
    assert dict(span.attributes or {}) == {
        "ledger.command": "open",
        "ledger.stream_id": "account-1",
    }
    assert span.status.status_code == StatusCode.UNSET
    assert recorded.counts() == {(("command", "open"), ("outcome", "accepted")): 1}
    assert recorded.log_lines() == []


def test_a_rejection_carries_the_core_code_everywhere(recorded: Recorded) -> None:
    store = InMemoryEventStore()
    _ = recorded.telemetry.handle(store, "account-1", Command(CommandId(1), OpenAccount()))
    withdraw = Command(CommandId(2), Withdraw(Amount(5)))
    result = recorded.telemetry.handle(store, "account-1", withdraw)
    assert result == InsufficientFunds(balance=Amount(0), requested=Amount(5))
    rejected = recorded.spans.get_finished_spans()[-1]
    assert (rejected.attributes or {})["error.type"] == "insufficient-funds"
    assert rejected.status.status_code == StatusCode.UNSET
    key = (("command", "withdraw"), ("error.type", "insufficient-funds"), ("outcome", "rejected"))
    assert recorded.counts()[key] == 1
    [line] = recorded.log_lines()
    assert rejected.context is not None
    assert line["trace_id"] == format(rejected.context.trace_id, "032x")
    assert line["span_id"] == format(rejected.context.span_id, "016x")
    assert {k: v for k, v in line.items() if k not in {"trace_id", "span_id"}} == {
        "level": "INFO",
        "logger": "ledger-test",
        "message": "command rejected",
        "code": "insufficient-funds",
        "command": "withdraw",
        "stream_id": "account-1",
    }


def test_a_lost_race_is_a_failure(recorded: Recorded) -> None:
    command = Command(CommandId(1), OpenAccount())
    assert recorded.telemetry.handle(AlwaysConflicts(), "a", command) == Conflict(0, 1)
    [span] = recorded.spans.get_finished_spans()
    assert span.status.status_code == StatusCode.ERROR
    assert (span.attributes or {})["error.type"] == "conflict"
    key = (("command", "open"), ("error.type", "conflict"), ("outcome", "failed"))
    assert recorded.counts() == {key: 1}
    assert recorded.log_lines()[0]["message"] == "command failed"


def test_outcomes_are_classified_by_their_code() -> None:
    corrupt = UnexpectedEvent(AccountOpened(CommandId(1)))
    assert classify(()) == ("accepted", None)
    assert classify(Conflict(0, 1)) == ("failed", "conflict")
    assert classify(corrupt) == ("failed", "corrupt-history")
    assert classify(InsufficientFunds(Amount(0), Amount(1))) == ("rejected", "insufficient-funds")


def test_every_command_has_its_api_name() -> None:
    kinds = [OpenAccount(), Deposit(Amount(1)), Withdraw(Amount(1)), CloseAccount()]
    assert [command_name(kind) for kind in kinds] == ["open", "deposit", "withdraw", "close"]


def test_a_log_line_outside_a_span_has_no_trace_id() -> None:
    record = logging.LogRecord("ledger", logging.WARNING, __file__, 1, "plain %s", ("text",), None)
    assert json.loads(JsonFormatter().format(record)) == {
        "level": "WARNING",
        "logger": "ledger",
        "message": "plain text",
    }


def test_the_global_telemetry_names_its_instruments(monkeypatch: pytest.MonkeyPatch) -> None:
    spans = InMemorySpanExporter()
    tracer_provider = TracerProvider()
    tracer_provider.add_span_processor(SimpleSpanProcessor(spans))
    reader = InMemoryMetricReader()
    meter_provider = MeterProvider(metric_readers=[reader])
    monkeypatch.setattr(trace, "get_tracer", tracer_provider.get_tracer)
    monkeypatch.setattr(metrics, "get_meter", meter_provider.get_meter)
    try:
        observed = CommandTelemetry.from_global()
        store = InMemoryEventStore()
        _ = observed.handle(store, "account-1", Command(CommandId(1), OpenAccount()))
        assert observed.logger.name == "ledger"
        [span] = spans.get_finished_spans()
        assert span.instrumentation_scope is not None
        assert span.instrumentation_scope.name == "ledger"
        data = reader.get_metrics_data()
        assert data is not None
        [resource] = data.resource_metrics
        [scope] = resource.scope_metrics
        assert scope.scope.name == "ledger"
        [metric] = scope.metrics
        assert (metric.name, metric.unit, metric.description) == (
            "ledger.commands",
            "{command}",
            "Commands handled, by outcome.",
        )
    finally:
        tracer_provider.shutdown()
        meter_provider.shutdown()


def test_nothing_is_set_up_without_an_endpoint() -> None:
    assert build_providers({}) is None
    assert build_providers({"OTEL_EXPORTER_OTLP_ENDPOINT": ""}) is None
    assert configure({}) is False


def test_an_endpoint_installs_the_sdk_and_json_logs(monkeypatch: pytest.MonkeyPatch) -> None:
    installed: list[object] = []
    monkeypatch.setattr(trace, "set_tracer_provider", installed.append)
    monkeypatch.setattr(metrics, "set_meter_provider", installed.append)
    logger = logging.getLogger("ledger")
    before = list(logger.handlers)
    try:
        assert configure({"OTEL_EXPORTER_OTLP_ENDPOINT": "http://127.0.0.1:4318"}) is True
        [tracer_provider, meter_provider] = installed
        assert isinstance(tracer_provider, TracerProvider)
        assert isinstance(meter_provider, MeterProvider)
        assert tracer_provider.resource.attributes["service.name"] == "ledger"
        config = meter_provider._sdk_config  # pyright: ignore[reportPrivateUsage] -- no public getter
        assert config.resource.attributes["service.name"] == "ledger"
        readers = meter_provider._metric_readers  # pyright: ignore[reportPrivateUsage] -- as above
        assert [type(reader) for reader in readers] == [PeriodicExportingMetricReader]
        [handler] = [handler for handler in logger.handlers if handler not in before]
        assert isinstance(handler, logging.StreamHandler)
        assert cast("logging.StreamHandler[TextIO]", handler).stream is sys.stdout
        assert isinstance(handler.formatter, JsonFormatter)
        assert logger.level == logging.INFO
    finally:
        logger.handlers = before
        logger.setLevel(logging.NOTSET)
        for provider in installed:
            if isinstance(provider, TracerProvider | MeterProvider):
                provider.shutdown()

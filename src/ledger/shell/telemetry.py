"""Telemetry, in the shell only: OpenTelemetry traces and metrics, and JSON logs with the trace id.

Nothing is exported unless `OTEL_EXPORTER_OTLP_ENDPOINT` is set. `configure` then installs the
SDK's tracer and meter providers with OTLP/HTTP exporters (which read the endpoint and the other
`OTEL_*` variables themselves) and a JSON log handler on stdout. Without it, the OpenTelemetry API
keeps its no-op providers, so the gate and the tests need no collector. The core is never
instrumented: `.importlinter` forbids `opentelemetry` there.

Every command records one span, one count on `ledger.commands` and, unless it was accepted, one
log line, all keyed by `error.type`: the core's stable error code (docs/operations.md).
"""

import json
import logging
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final, Self, cast, final, override

from opentelemetry import metrics, trace
from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.metrics import Counter
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.trace import StatusCode, Tracer, format_span_id, format_trace_id

from ledger.core import (
    AlreadyClosed,
    AlreadyOpen,
    BalanceOverflow,
    CloseAccount,
    Command,
    CommandKind,
    Deposit,
    InsufficientFunds,
    NonZeroBalance,
    NotOpen,
    OpenAccount,
    UnexpectedEvent,
    Withdraw,
    ZeroAmount,
)
from ledger.shell.handler import HandleResult, handle
from ledger.shell.store import Conflict, EventStore

ENDPOINT_VARIABLE: Final = "OTEL_EXPORTER_OTLP_ENDPOINT"
"""OpenTelemetry's standard variable; telemetry is exported only when it is set."""

INSTRUMENTATION: Final = "ledger"
"""The tracer, meter and logger name, and the default `service.name`."""

LOG_FIELDS: Final = "ledger_fields"
"""The log record attribute that carries a line's structured fields to `JsonFormatter`."""

CONFLICT: Final = "conflict"
"""`error.type` when another writer appended first: a shell failure, not a business rule."""

CORRUPT_HISTORY: Final = "corrupt-history"
"""`error.type` when the stored history does not replay: a shell failure, not a business rule."""


def configure(environment: Mapping[str, str]) -> bool:
    """Install OTLP exporters and JSON logs when the endpoint is set; return whether it was."""
    providers = build_providers(environment)
    if providers is None:
        return False
    tracer_provider, meter_provider = providers
    trace.set_tracer_provider(tracer_provider)
    metrics.set_meter_provider(meter_provider)
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    logger = logging.getLogger(INSTRUMENTATION)
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    return True


def build_providers(environment: Mapping[str, str]) -> tuple[TracerProvider, MeterProvider] | None:
    """The SDK providers with OTLP/HTTP exporters, or None when no endpoint is configured."""
    if not environment.get(ENDPOINT_VARIABLE):
        return None
    resource = Resource.create({"service.name": INSTRUMENTATION})
    tracer_provider = TracerProvider(resource=resource)
    tracer_provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    reader = PeriodicExportingMetricReader(OTLPMetricExporter())
    return tracer_provider, MeterProvider(resource=resource, metric_readers=[reader])


class JsonFormatter(logging.Formatter):
    """One JSON object per line, with the current span's `trace_id` and `span_id` if any."""

    @override
    def format(self, record: logging.LogRecord) -> str:
        line: dict[str, object] = {
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        context = trace.get_current_span().get_span_context()
        if context.is_valid:
            line["trace_id"] = format_trace_id(context.trace_id)
            line["span_id"] = format_span_id(context.span_id)
        line.update(cast("dict[str, str]", record.__dict__.get(LOG_FIELDS, {})))
        return json.dumps(line)


def command_name(kind: CommandKind) -> str:
    """The command's name in the HTTP API and in telemetry attributes."""
    match kind:
        case OpenAccount():
            return "open"
        case Deposit():
            return "deposit"
        case Withdraw():
            return "withdraw"
        case CloseAccount():
            return "close"


def classify(result: HandleResult) -> tuple[str, str | None]:
    """The outcome (`accepted`, `rejected` or `failed`) and the `error.type`, if any."""
    match result:
        case tuple():
            return "accepted", None
        case Conflict():
            return "failed", CONFLICT
        case UnexpectedEvent():
            return "failed", CORRUPT_HISTORY
        case (
            AlreadyOpen()
            | NotOpen()
            | AlreadyClosed()
            | ZeroAmount()
            | InsufficientFunds()
            | BalanceOverflow()
            | NonZeroBalance()
        ):
            return "rejected", result.code


@final
@dataclass(frozen=True, slots=True)
class CommandTelemetry:
    """Where one command's span, count and log line go."""

    tracer: Tracer
    commands: Counter
    logger: logging.Logger

    @classmethod
    def from_global(cls) -> Self:
        """Use the globally installed providers: no-ops unless `configure` installed the SDK."""
        meter = metrics.get_meter(INSTRUMENTATION)
        counter = meter.create_counter(
            "ledger.commands",  # pragma: no mutate -- OpenTelemetry instrument names ignore case
            unit="{command}",
            description="Commands handled, by outcome.",
        )
        return cls(trace.get_tracer(INSTRUMENTATION), counter, logging.getLogger(INSTRUMENTATION))

    def handle(self, store: EventStore, stream_id: str, command: Command) -> HandleResult:
        """Handle one command with `ledger.shell.handle` and record its outcome."""
        name = command_name(command.kind)
        span_attributes = {"ledger.command": name, "ledger.stream_id": stream_id}
        with self.tracer.start_as_current_span(
            "ledger.command", attributes=span_attributes
        ) as span:
            result = handle(store, command)
            outcome, error_type = classify(result)
            attributes = {"command": name, "outcome": outcome}
            if error_type is not None:
                attributes["error.type"] = error_type
                span.set_attribute("error.type", error_type)
                fields = {"code": error_type, "command": name, "stream_id": stream_id}
                self.logger.info("command %s", outcome, extra={LOG_FIELDS: fields})
            if outcome == "failed":
                span.set_status(StatusCode.ERROR)
            self.commands.add(1, attributes)
        return result

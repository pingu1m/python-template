# Operations

**Status:** built: telemetry in the shell (`src/ledger/shell/telemetry.py`), the error-code
convention with a test that keeps the table below equal to the core's codes, `replay-check` (run in
the gate), and placeholder SLOs in `ops/slo.yaml`. **Not built:** alerts, a scheduled
`replay-check` against a deployed store, and paging; the template deploys nowhere yet
([release.md](release.md)). SLOs and alerts: [slo.md](slo.md). Postmortems:
[postmortem-template.md](postmortem-template.md).

## Telemetry lives in the shell

The core stays pure and returns typed errors; instrumentation never enters it.

| Signal | Python, late 2026 | Use |
|---|---|---|
| Traces | Stable | OTLP from the shell |
| Metrics | Stable | OTLP from the shell |
| Logs | Development (the API lives in `_logs` modules) | structured JSON to stdout with `trace_id` and `span_id`; OTLP export optional |

(official: OpenTelemetry's Python docs; the project's GitHub README says logs are stable, so the
sources disagree.)

`src/ledger/shell/telemetry.py` uses `opentelemetry-api`, `opentelemetry-sdk` and the OTLP/HTTP
exporter. The HTTP service calls `configure` once at start-up: when `OTEL_EXPORTER_OTLP_ENDPOINT`
is set it installs the SDK's tracer and meter providers and a JSON log handler on stdout (each line
carries `trace_id` and `span_id`); when it is not, nothing is installed, so the gate and the tests
need no collector. The exporters read the other standard `OTEL_*` variables themselves. The
core-is-pure contract in `.importlinter` forbids `opentelemetry` in `ledger.core`.

## One error-code convention

OpenTelemetry's `error.type` is stable and asks for predictable, low-cardinality, documented values,
never set on success (official). The core's error `code`s (`account-closed`, `insufficient-funds`,
...) are exactly that, so they key everything:

- Every command gets one `ledger.command` span; a rejected or failed command sets `error.type` to
  its code on it, and a failed one also sets the span status to error.
- The counter `ledger.commands` carries `command`, `outcome` (`accepted`, `rejected` or `failed`)
  and, unless accepted, `error.type`.
- One JSON log line per rejection or failure: `code`, `command`, `stream_id`, `trace_id`.
- `tests/tools/test_error_codes.py` checks that the rejection table below lists exactly the codes
  of the core's `DomainError` union, so a new code can't ship without a row here.

Rejection codes, from the core (HTTP `422`; a domain rejection is a correct answer, so it counts
as a success for the availability SLI):

| Code | Meaning |
|---|---|
| `already-open` | the account is already open |
| `not-open` | the account has not been opened |
| `account-closed` | the account is closed and accepts nothing more |
| `zero-amount` | a deposit or withdrawal of zero |
| `insufficient-funds` | the withdrawal would take the balance below zero |
| `balance-overflow` | the deposit would push the balance past 2^64 − 1 |
| `non-zero-balance` | only an account with a zero balance can be closed |

Failure codes, from the shell (these count against availability):

| Code | HTTP | Meaning |
|---|---|---|
| `invalid-request` | 400 | the body or path failed the boundary's strict parsing; no command was decided |
| `conflict` | 409 | another writer appended first; the client retries with the same command id |
| `corrupt-history` | 500 | the stored events do not replay (`UnexpectedEvent`) |
| `unreadable-event` | 500 | a stored event has a type or version this core has no upcaster for |

## Invariant monitor by replay (`replay-check`)

Datadog turns TLA+ specs into runtime monitors; one found a data bug in under 0.01% of placements
that tests had missed, at about 2% p90 CPU (study, self-reported). The template's simpler version:

```bash
uv run python -m ledger replay-check contracts/ledger/basic.scenario contracts/events/ledger/v1
uv run python -m ledger replay-check --database-url "$LEDGER_DATABASE_URL"
```

It reads each history (a scenario run through the shell, a corpus stream, or every stream in a
PostgreSQL store), folds it through `evolve` from the initial state, re-checks the history
invariants with `ledger.core.invariants` (the predicates the property tests call, not a copy:
`replay-matches`, `conservation`, `closed-is-final`, `projection-matches-replay`), compares a
stored account summary with a fresh fold of the events it claims to cover, prints one line per
stream and exits 1 on any disagreement. The per-command laws in `tests/laws.py` check single
decisions, not stored histories, so they stay in the tests.

The gate runs it on the scenario and the golden corpus (`replay-check`). **Not built:** a scheduled
run against a deployed store that emits `ledger.invariant.violations` (alert on > 0), and recording
in the spec which invariants are monitored at runtime (an owner edit).

## What pages

- Page only for symptoms that are urgent, actionable and user-visible; every page actionable
  (official: Google SRE Book).
- Every alert has a runbook entry below; run a new alert non-paging for about a week first; aim
  for at most two incidents per shift (official: SRE Workbook).
- Burn-rate rules and the low-traffic caveat: [slo.md](slo.md).

## Runbooks

One entry per alert, each also readable by agents through the `incident-rca` skill
(`.claude/skills/incident-rca/`):

| Alert | First check | Mitigation |
|---|---|---|
| Availability burn (fast) | the last deploy's evidence bundle and `Agent:` trailer | roll back first |
| Latency burn | traces of the slowest commands | roll back, or turn the newest flag off |
| `ledger.invariant.violations` > 0 | `replay-check` output for the stream | freeze writes to the stream; a person decides |

## On-call context, in order

Alert → runbook entry → trace for the failing `trace_id` → `replay-check` output → the last
deploy's PR and evidence bundle → `git log` trailers (`Agent:`). The owner of a service's `specs/`
is its paging owner until [team.md](team.md#on-call) assigns a rotation; no code path is unowned
because an agent wrote it.

## Ops agents and the kill switch

Ops agents propose; people decide. Each tool an agent can call has its own least-privilege
identity, a `--dry-run` default, a rate limit, one safety check before any production change, and
a pause that stops every agent action ([trusted-merge.md](trusted-merge.md#ops-agents)). AI
incident tools are unproven: vendors give "up to 95%" faster resolution with no baseline (vendor
⚠); the newest independent benchmark tops out at 0.68–0.78 joint root-cause accuracy, and about
30% of a strong model's correct answers lacked the evidence (study: Cloud-OpsBench). The
postmortem template records whether the agent's first hypothesis was right, so you measure your
own tool.

## Error-budget freeze

When the 4-week error budget is spent, halt every change except P0 and security fixes until the
service is back within its SLO (official: SRE Workbook's example policy). In lane terms (opinion
on the mapping): only reverts, P0 fixes and security fixes merge; every other lane waits. Until a
merge controller exists ([trusted-merge.md](trusted-merge.md)), this is a manual rule the owner
applies. A single incident using more than 20% of the budget gets a postmortem with at least one
P0 action item (official).

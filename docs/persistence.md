# Persistence and data

**Status:** built: a PostgreSQL store (`src/ledger/shell/pg_store.py`) behind the same `EventStore`
Protocol as the in-memory one, one migration (`migrations/0001_events.sql`), event versions with a
pure upcaster (`src/ledger/core/upcast.py`), a golden corpus (`contracts/events/ledger/v1/`), the
account summary projection with its checkpoint, one store-law suite for both stores, and the
`store-integration` CI job. **Next step, not built:** backups and the restore drill, the API
fixture set, oasdiff, and the `no-pii-in-events` check. The new paths (`migrations/`,
`contracts/events/`, `contracts/api/`, `src/ledger/core/upcast.py`) are lane D
([trusted-merge.md](trusted-merge.md#lane-d-paths)). Where the parts that are not event-sourced go:
[ARCHITECTURE.md](../ARCHITECTURE.md#where-non-event-sourced-code-goes).

Evidence caveat: the only empirical study of event-sourced systems (Overeem et al., 2021) covers 19
systems on .NET, JVM, PHP, Ruby, Go and Scala; none in Python, Rust or Node, and nothing newer
(study).

## The store

- **Postgres, behind the `EventStore` Protocol, with a hand-written adapter**: `PgEventStore` in
  `src/ledger/shell/pg_store.py`, psycopg 3.3. One instance is one account's stream. No
  event-sourcing framework (`eventsourcing`, Emmett, KurrentDB): the core is already a decider, and
  a framework would replace the shape this template teaches (opinion). They are the options for
  when you outgrow the adapter.
- **Schema** (`migrations/0001_events.sql`): one `events` table with `global_position` (identity),
  `transaction_id xid8 DEFAULT pg_current_xact_id()`, `stream_id`, `stream_version`, `event_type`,
  `event_version`, `payload jsonb`, `recorded_at`, and `UNIQUE (stream_id, stream_version)`; an
  index on `(transaction_id, global_position)`.
- **Append:** in one transaction, check the stream's length, then insert with
  `stream_version = expected + i`. A concurrent writer that inserts the same version first makes
  the insert fail with a unique violation (SQLSTATE `23505`), which maps to the same `Conflict` the
  in-memory store returns, so `append(expected, events)` keeps its meaning. Command-id idempotency
  stays in the pure core.
- **SQLite** only for a single-process service: one writer at a time, and WAL does not work over a
  network filesystem (official).

## The read rule: `xid8`, not the position

Sequence values are taken before commit and never reused, so gaps appear and rows commit out of
order (official: PostgreSQL docs). A poller reading by `global_position` silently skips a row that
commits late. Marten shipped exactly this bug, fixed in July 2026: a projection reported "caught
up" while committed events were unprojected (official, maintainer thread).

**Rule:** projections read in `(transaction_id, global_position)` order and only rows with
`transaction_id < pg_snapshot_xmin(pg_current_snapshot())` (guideline: Dudycz, Emmett's author).
`catch_up_summaries` does exactly this, and
`test_the_projection_never_skips_an_event_that_commits_late` holds one transaction open while a
later one commits to show it.
The simpler alternative, a table lock on insert as the `eventsourcing` library does, serialises
writers (official).

## Event versioning and upcasters

Start with a weak schema plus an explicit version, then pure upcasters: the study's advice, and
what 11 and 12 of its 25 engineers used (study).

A stored event is a fact that was accepted under the rules of its day. Replay applies facts and
never re-checks rules: `evolve` rejects only an event that can't follow the state (an overflow, a
negative total, a repeated command id), and every business rule (a limit, a cap, a date) lives in
`decide`. A rule checked in `evolve` would apply to old history too, so tightening it would make
stored streams unreplayable. The corpus replay below catches that only when the corpus holds an
event the new rule would refuse, so keep events at the old limits in it.

- The stored envelope carries `event_version` (an int, starting at 1) beside `event_type`; domain
  events stay unversioned.
- `src/ledger/core/upcast.py` holds `encode` (domain event to the current stored form) and
  `upcast` (any known stored version to the domain event, or `UnreadableEvent`): pure and total.
  Payload fields a reader doesn't know are ignored, so a newer writer's additions don't break it.
- In-place changes are additions with defaults only; never rename (guideline: Young). A rename or
  removal is a new `event_version` with an upcaster (official: `eventsourcing`'s
  `upcast_vX_vY`). So is an added field that an old reader would misread by ignoring it: if a
  booking gains `channel` and a reader that drops it would treat a desk booking as an online one,
  bump the version; if ignoring it keeps the old meaning (a free-text note), add it in place.
- Versions are per event type: `CURRENT_VERSIONS` in `upcast.py` maps each type to the version
  `encode` writes, and each `upcast` case matches one type at one version. Bumping one event adds
  one case (the old version upcast to the new event with the default that keeps its old meaning)
  and a new corpus folder (`contracts/events/<domain>/v2/`) holding streams that mix both
  versions; the other events keep version 1.
- A new event type needs no version bump: add it to `CURRENT_VERSIONS` at version 1, and put its
  golden events in a new stream file in the existing version folder (`0003-<name>.json` in `v1/`),
  with a new key in that folder's `expected-state.json` (it may only gain keys). Existing files
  stay as they are. replay-check and `tests/test_replay_check.py` find the new file themselves.
- Copy-and-replace is the last resort and needs an ADR: copied events reach projections as new
  ones and can repeat side effects such as an email or a charge (guideline: Young).
- Snapshots: none while streams are short. A snapshot must carry the core's schema version and be
  discarded on mismatch ([functional-patterns.md](functional-patterns.md#not-in-the-template-yet)).

## The golden corpus

A frozen set of old events every version must still read: `contracts/events/ledger/v1/*.json`,
one stream per file, in the format the sibling templates share, plus one `expected-state.json`.
Tests: every corpus file upcasts and the replayed state and summary equal the expected ones
(`tests/shell/test_corpus.py`); `upcast(encode(e)) == e` as a property
(`tests/core/test_upcast.py`); and a tidy check that fails if an existing corpus file (any `.json`
under `contracts/events/`) is modified or deleted (`git diff --diff-filter=MD` against the merge
base with `origin/main`; `expected-state.json` may only gain keys). The corpus README is prose and
stays editable. A new project deletes the template's example corpus once, through the owner's
bootstrap allowance ([repository-setup.md](repository-setup.md#starting-a-new-project)). `replay-check` also runs on the corpus in the gate.
Spec: an `old-events-replay` invariant naming those tests is for the owner to add.

## Projections

Delivery is at-least-once, so handlers are idempotent; the checkpoint is written **in the same
transaction** as the read-model rows (official: Marten). `catch_up_summaries` folds new events into
`account_summaries` through the core's `project`, skips any event at or below a summary's own
position, and moves the `projection_checkpoints` row in the same transaction. Rebuilding
projections is the top operational pain the study reports (10 engineers; study), so each
projection rebuilds alone: truncate its tables and reset its checkpoint, then catch up. Lag = head
`(transaction_id, global_position)` minus the checkpoint; not exposed as a metric yet.

## Migrations

- **Names.** A new file is `YYYYMMDDHHMM_what_it_does.sql`, the UTC minute it was written
  (`date -u +%Y%m%d%H%M`), never "the next integer": two branches written in parallel cannot pick
  the same id. `scripts/dev/migrations-check` (in `just lint-fast` and `just test`) refuses a
  duplicate, a non-time or future id and an out-of-order name; `0001_events.sql` predates the rule
  (`MIGRATIONS_LEGACY` in `scripts/dev/project.sh`). `just deploy` migrates a release that carries a
  newer schema after a backup, and `just rollback` to an older schema needs `--restore`
  ([dev-flow.md](dev-flow.md)).
- Plain SQL files in `migrations/`, applied in file-name order, each in one transaction
  (`psql -v ON_ERROR_STOP=1 --single-transaction -f`, or your deploy tool). No Alembic: there are
  no ORM-modelled tables. Forward only: roll back by rolling forward.
- `squawk --assume-in-transaction` checks every migration in the `store-integration` job. Each
  file sets `lock_timeout` and `statement_timeout` before its DDL, so a migration waiting on a
  lock fails fast instead of queueing every query behind it (official: PostgreSQL docs).
- **Expand and contract** (guideline: Fowler): one PR is an expand or a contract, never both; a
  contract PR names its expand PR and merges after one deploy of it. Migration files are
  append-only, enforced by tidy like the corpus.
- The `store-integration` CI job starts a Postgres service container, applies every migration to a
  fresh schema per test (`tests/postgres.py`) and runs one store-law suite against both stores
  (`tests/shell/test_store_laws.py`): append then load in order; a stale or future expected length
  conflicts and writes nothing; two writers at the same length, exactly one wins. On top of that,
  for PostgreSQL only (`tests/shell/test_pg_store.py`): a colliding insert held open by another
  transaction maps to `Conflict`, and the projection never skips an out-of-order commit. The
  concurrency simulation runs against both stores. The gate skips the PostgreSQL tests (a skip is
  not a pass); the job is not a required check yet ([ci-budget.md](ci-budget.md)).
- The tests read `TEST_DATABASE_URL`. `store-integration` also sets `TEST_DATABASE_REQUIRED`, so
  there a missing URL fails every database test instead of skipping it, and the run fails if no
  test reached the database: a green job means the store tests ran. Neither name contains the
  package name, so a rename can't put the job and the tests out of step. Mutation testing without
  the database reports the code only database tests reach as `no tests`; CI's `mutants` job sets
  the URL and only the URL: with `TEST_DATABASE_REQUIRED` too, every mutant run that reaches no
  database would fail, which mutmut counts as a kill. Locally:
  `TEST_DATABASE_URL=postgresql://user:password@localhost:5432/db uv run pytest`.

## Retiring a table

Squawk bans `DROP TABLE` (`ban-drop-table`), because a running deploy may still read the table. So
a table goes in two PRs, expand then contract:

1. **Expand:** the code stops reading and writing the table (for the example, `catch_up_summaries`,
   `load_summary` and `SUMMARY_PROJECTION` in `src/ledger/shell/pg_store.py`); nothing in the
   schema changes. Deploy it.
2. **Contract**, after one deploy of the expand: a new migration drops the table and its
   checkpoint row, with squawk's ignore comment on the line before the statement and a reason:

```sql
SET lock_timeout = '1s';
SET statement_timeout = '5s';
-- account_summaries is unread since the expand PR (#<number>), deployed on <date>.
-- squawk-ignore ban-drop-table
DROP TABLE account_summaries;
DELETE FROM projection_checkpoints WHERE name = 'account_summaries';
```

That is how a project built from the template retires the example's `account_summaries` table if
it keeps `0001_events.sql`. A project that has never deployed can instead delete the example
migration through the allowance and write its own under a new number, such as `0002_<yours>.sql`:
a listed path may be deleted but never written again
([repository-setup.md](repository-setup.md#starting-a-new-project)).

## Backup and restore

Point-in-time recovery needs WAL archiving; `pg_dump` cannot be part of it (official). Verify
backups on a schedule (pgBackRest `verify`), and run a **monthly restore drill**: restore to a
time target on a scratch instance, run `replay-check` ([operations.md](operations.md)), record the
result. A verify tool alone doesn't prove a backup; only a test restore does (official:
`pg_verifybackup` docs). Projections are rebuilt, not backed up.

## Personal data

Events carry subject ids, never personal data; personal data lives in a mutable, deletable
`subjects` table (one of the study's systems kept the two in separate stores; study). Crypto-shredding
(a key per subject, deleted to forget) only with an ADR: it is only as good as the key management,
and its GDPR status is disputed (guideline). A `no-pii-in-events` invariant with a schema test is a
suggestion, not evidence-backed (opinion).

## API contract

The HTTP shell (`src/ledger/http/`, FastAPI with `separate_input_output_schemas=False`, so one
schema per model reaches TypeScript) generates `contracts/api/ledger.openapi.json`: one command
endpoint (`POST /accounts/{account_id}/commands`) and one read endpoint
(`GET /accounts/{account_id}`), errors as an `ErrorBody` with the core's stable `code`. The gate
regenerates the file (`openapi`) and fails on any difference. The Rust template serves the same
contract; the TypeScript template generates its types from this file with `openapi-typescript`
pinned to 7.13.0, which is in maintenance mode (official); orval is the replacement path. A change
to the file is lane D. **Not built:** oasdiff's breaking-change check against `main` (check the CLI
flag first; it was not confirmed) and a shared fixture set (*contracts/api/fixtures/*: integers
over 2^53, missing against null, unknown enum values, timestamps, error shapes). No protobuf until
there is service-to-service RPC.

### Calling the backend from the browser

A frontend made from `pingu1m/typescript-frontend-template` reads the API's URL from a build-time
variable (`VITE_API_URL`) and calls the two endpoints with `fetch`
([its persistence doc](https://github.com/pingu1m/typescript-frontend-template/blob/main/docs/persistence.md#calling-the-backend-from-the-browser)).
The URL ships in the browser bundle, so it is never a secret.

- **One origin is the default.** Serve the built app and the API under the same origin (a reverse
  proxy routes `/api/` to this service), so the browser sends no preflight and this service sends
  no CORS headers. The frontend's URL is then the path prefix (`/api`).
- **Two origins** need CORS: set `LEDGER_CORS_ORIGINS` to a comma-separated allow-list of exact
  frontend origins (`https://app.example.com,http://localhost:5173`). `app_from_environment` then
  adds Starlette's `CORSMiddleware` for those origins and the two methods the endpoints use (`GET`,
  `POST`), without credentials; Starlette always allows `Content-Type`, the one header a JSON call
  adds. Unset, the service sends no CORS
  headers at all, and a browser on another origin can't read its responses. Never list `*` for an
  API that takes credentials (official: MDN, Fetch standard).
- Calls from outside a browser (curl, a script, the tests) skip CORS entirely, so a working call
  from them says nothing about the page; check once from the built app in a browser.

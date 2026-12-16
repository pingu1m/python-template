# python-template

A starting point for Python projects where most code is written by AI agents and most changes should
merge on machine-checked evidence instead of a human reading the diff. It is the Python sibling of
[`pingu1m/rust-template`](https://github.com/pingu1m/rust-template) and
[`pingu1m/typescript-frontend-template`](https://github.com/pingu1m/typescript-frontend-template):
same example domain, same spec, same contract scenarios, same evidence format.

It is a small, working project (an event-sourced bank-account example) that already has the whole setup:

- **A pure functional core** (`src/ledger/core`): `decide`, `evolve` and `replay` over frozen
  dataclasses and unions, no I/O, errors as values with stable codes, a checked `Amount` that
  matches Rust's `u64`.
- **A thin imperative shell** (`src/ledger/shell`): an event store behind a `Protocol` with
  optimistic concurrency, and `handle`; plus a `ledger` CLI that parses JSON lines with Pydantic in
  strict mode.
- **A small real service:** a Postgres event store (psycopg 3, `migrations/`, a projection with a
  checkpoint in the same transaction), a FastAPI shell with a generated OpenAPI contract
  (`contracts/api/`), versioned events with a golden corpus (`contracts/events/`), `replay-check`,
  OpenTelemetry traces, metrics and JSON logs, a non-root Docker image and `ops/slo.yaml`.
- **Human-owned intent:** an approved spec package (`specs/ledger.md`) and executable acceptance
  scenarios (`contracts/`) that agents read but don't change without the owner.
- **Evidence at several strengths:** unit tests, Hypothesis properties, laws that Hypothesis samples
  and CrossHair searches, the shared contract scenarios, a deterministic concurrency simulation
  (with a test that it catches a broken store), diff-scoped mutation testing, and a Lean model
  with eight kernel-checked theorems that the Python core is differentially tested against (the
  proofs are about the model; Python is tied to it by testing, not proof). Projects get the Lean
  model only when they answer Copier's `formal_model` question yes (default no; see
  [docs/adr/0002-formal-model-opt-in.md](docs/adr/0002-formal-model-opt-in.md)).
- **One gate:** `uv run python -m tools.gate ci` runs Ruff format and lint, basedpyright
  (`recommended`, no `Any`), pytest, Import Linter, typos, tidy (including invisible characters),
  spec-evidence, spec-ears, zizmor on the workflows, the licence allow-list and pip-audit: about 9 s on an
  Apple M4 Pro Mac mini with warm caches, 12 to 14 s on a first run (pip-audit's network call
  included). CI adds a gitleaks secret scan.
- **Evidence files:** `uv run python -m tools.gate evidence` writes
  `target/evidence/evidence.json`, binding gate results to the commit, Python, uv, lockfile and
  policy files. CI's last job bundles that file with the result of every other job (`mutants`,
  `crosshair`, `lean`) into `bundle.json`; CI signs both with artifact attestations on public
  repositories.
- **Agent setup:** `AGENTS.md` (short index), `CLAUDE.md` (imports it), `.claude/settings.json`
  (permissions plus hooks: lint after every edit; lint, types, tests, imports, tidy and
  spec-evidence before stopping; no edits
  to the gate config) and a `decider-core` skill.
- **Supply chain:** `uv.lock` with `--locked` everywhere, a 7-day release cooldown, every tool
  pinned, pip-audit over the whole lock, a licence allow-list, every CI action pinned to a commit,
  Renovate (`renovate.json`) for updates and a signed CycloneDX SBOM per run
  ([docs/security.md](docs/security.md)).

## Which template?

Three sibling templates share one example domain, one spec, one set of contract scenarios and one
evidence idea. Pick by what you are building:

| You are building | Use | Why |
|---|---|---|
| A backend, CLI or library where some rules need a proof about the shipped code | [`rust-template`](https://github.com/pingu1m/rust-template) | Kani proves harnesses over the real code; opt-in Lean and Aeneas connect proofs to it |
| A Python service, data tool or library | `python-template` (this one) | A strongly checked core inside a tested shell; an opt-in Lean model tied to the core by differential testing, not proof |
| A browser frontend (TypeScript and React) | [`typescript-frontend-template`](https://github.com/pingu1m/typescript-frontend-template) | The same decider core in TypeScript, UI flows as XState machines, Playwright and axe for the browser |

**Backend plus frontend:** use two repositories, one from a backend template and one from the
frontend template. Keep one copy of the shared contract scenarios (`contracts/`) as the source of
truth and run them in both, as the three templates already do with `contracts/ledger/`. The
backend's API contract is `contracts/api/ledger.openapi.json`; the frontend builds its client
against a copy of it ([docs/README.md](docs/README.md#lifecycle-map)).

## The engineering manual

[`docs/README.md`](docs/README.md) is the single source of truth for the whole approach: the
verification stack, the functional patterns, code quality, how most PRs merge on evidence (lanes,
merge controller, audits, metrics), spec governance, the GitHub settings you must configure, the
CI budget, Python's proof boundary, agent setup, and the research behind it.
[`docs/delivery-metrics.md`](docs/delivery-metrics.md) says what to measure once you ship.

## Use it for a new project

1. Create it with Copier, so later template changes can still be merged in:

   ```bash
   uvx --from 'copier==9.19.1' copier copy --vcs-ref HEAD git@github.com:pingu1m/python-template.git my-project
   ```

   [docs/template-sync.md](docs/template-sync.md#creating-a-project) says why the SSH URL and
   `--vcs-ref HEAD` (no release is tagged yet). Copier fills in `.github/CODEOWNERS` and writes a
   short project README. Its `delivery` question picks how changes ship: `prototype` (the
   default) has no external CI; `just test` runs the gate on a clean commit and `just release`
   ships it ([docs/dev-flow.md](docs/dev-flow.md), [docs/prototype-flow.md](docs/prototype-flow.md)).
   `gated` keeps CI, pull requests and review; switch once real users, money or a second person
   depend on the project.
2. Rename the package in one command, `uv run python -m tools.rename_package <name>`, then replace
   the bank-account example with your domain in a spec PR (spec at `Status: draft`) and an implementation PR,
   keeping the shape: pure `decide`/`evolve` in `core`, effects in `shell`, a spec in `specs/`,
   scenarios in `contracts/`, properties and laws for each invariant. The `decider-core` skill
   walks through it, and the
   [starting-a-new-project checklist](docs/repository-setup.md#starting-a-new-project) lists every
   step and file.
3. Configure GitHub as described in [docs/repository-setup.md](docs/repository-setup.md): branch
   protection with the `gate` check (and `lean`, with the Lean model), code-owner review, the merge queue, and a
   separate identity for agents.

## Commands

```bash
uv sync --locked                                   # Python 3.14 and every pinned tool
just hooks                                         # once per clone: git hooks (humans only)
uv run python -m tools.gate ci                     # every gate; stop at the first failure
uv run python -m tools.gate evidence               # every gate; write target/evidence/evidence.json
uv run python -m tools.gate tidy                   # file size, suppressions, comments, guard config
uv run python -m tools.gate spec-evidence          # every invariant names evidence that exists
uv run python -m tools.gate spec-ears              # every requirement row is one EARS sentence
uv run --group mutation python -m tools.gate mutants origin/main   # mutation-test what changed
uv run --group symbolic crosshair check --analysis_kind=asserts tests/laws.py
printf '{"id": 1, "command": "open"}\n{"id": 2, "command": "deposit", "amount": 100}\n' | uv run ledger
```

## Why it is built this way

Agents can now produce far more changes than people can review. The answer is not more reviewers
but changing what needs review: humans approve **meaning** (a small set of stable specs and
contracts), and machines check **conformance** on every change (types, properties, contracts,
symbolic search, mutation scores), with the result recorded as evidence. A change that keeps the
approved contracts can merge on that evidence; a change to the contracts goes to a human.

Python can't prove much on its own, so this template gives a strongly checked core inside a tested
shell and says so; [`docs/deeper-verification.md`](docs/deeper-verification.md) explains where
proofs come from: the Lean oracle this template wires (opt-in for projects), or a Rust core via
PyO3 for a proof about shipped code.

## Not included yet

See the status notes in [`docs/`](docs/README.md): each page says what is in the template and what
you build or configure.

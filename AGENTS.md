# AGENTS.md

A Python project built so that agent-written changes arrive with machine-checked evidence. The
example domain is small event-sourced bank accounts; the shape (pure core, thin shell, human-owned
contracts) is the point. Read [ARCHITECTURE.md](ARCHITECTURE.md) for the codemap and
[docs/README.md](docs/README.md) for the engineering manual (how changes are verified and merged).

If this file or `docs/` disagrees with the code or the gate, the code wins; say so, and fix the doc
in the same PR.

## The gate

```bash
uv sync --locked                          # the locked environment (Python 3.14, every dev tool)
uv run python -m tools.gate ci            # every gate CI runs; must pass before you say "done"
uv run python -m tools.gate evidence      # the same gates, plus target/evidence/evidence.json
uv run python -m tools.gate --help        # the single checks: tidy, spec-evidence, spec-ears, mutants
```

The gate takes a few seconds. Run it once per feature or milestone; the hooks cover each edit.
The `just` commands that test, ship, deploy and roll back: [docs/dev-flow.md](docs/dev-flow.md).
Landing a change: [docs/landing.md](docs/landing.md) (time over budget only warns; mutation comes
after, `just test-slow`; code that can lose data or open access keeps the strict rules).
Policies: [skills](docs/agent-setup.md#skills), [delivery metrics](docs/delivery-metrics.md),
[security](docs/security.md), [agent cost](docs/agent-cost.md).

## From request to PR

Before coding, classify the request. If expected behavior, area or acceptance criteria are missing
or contradict `specs/`, ask at most five targeted questions in the issue, label it
`needs-clarification`, and stop.

| Relation | Spec change? | Plan file (`plans/`)? | Who approves |
|---|---|---|---|
| equivalence | no | only if it touches more than one module | machine evidence |
| same contract | no | if it touches more than one module | machine evidence |
| bug fix | no if the code is wrong; if the spec is wrong it is new behavior | no; show a test failing first | machine evidence |
| new behavior | **yes, a separate spec PR merged first** | yes | spec owner (CODEOWNERS) |

A spec PR changes `specs/` and `contracts/` only. A new spec is at `Status: draft` (evidence not
written yet is pending, not failing) and the implementation PR sets `approved`; an approved spec
stays approved and marks its new rows `pending:` and new scenarios `.scenario.pending`
(docs/spec-governance.md#changing-an-approved-spec). Never edit a spec and the core in the same PR.
Propose an ADR (`docs/adr/0000-template.md`, status `proposed`) when a change alters structure
(layers, packages, the core/shell split), a non-functional choice (security, availability, a
performance budget), a dependency or toolchain, an interface (a published API, event schema or
`contracts/` format) or a gate. Otherwise the plan's decision log is enough.

## While iterating

```bash
uv run pytest tests/core -x               # one area of tests
uv run ruff check . && uv run basedpyright
uv run lint-imports                       # architecture contracts
```

## After X, run Y

| After you… | Run |
|---|---|
| change `src/ledger/core` | `uv run pytest tests/core`; CrossHair searches the laws after the merge (local: `uv run --group symbolic crosshair check --analysis_kind=asserts tests/laws.py`) |
| change a domain rule | it's a spec change: `specs/` and `contracts/` first, in a spec PR; the spec-table law `expected` in `tests/laws.py`, and the Lean model in `verification/` if the project has one, change in the implementation PR (all owner-approved) |
| change `src/ledger/shell` | `uv run pytest tests/shell` (includes the concurrency simulation) |
| finish a change to `src/` | break each new rule once and see a test fail; `just test-slow` after it lands, or now `uv run --group mutation python -m tools.gate mutants origin/main` (uncommitted changes count; CI runs it after the merge) |
| change `src/ledger/shell/pg_store.py` or `migrations/` | `TEST_DATABASE_URL=postgresql://… uv run pytest tests/shell` (the `store-integration` job runs it on Postgres and fails if the database tests skip) |
| change `src/ledger/http` | `uv run python -m ledger.http.openapi --write contracts/api/ledger.openapi.json` (owner-approved), then the gate |
| change an event or its encoding | add an upcast and a corpus file in `contracts/events/`; never edit an old one |
| add a module | keep it in a layer of `.importlinter` and add it to the codemap in `ARCHITECTURE.md` |
| need a new dependency | **stop and ask**: propose the package, its PyPI link and why the standard library or existing deps don't do |

## Declare the relation of every change

Every PR says which one it is (the PR template asks):

- **equivalence**: a refactor; behavior must not change. Pin behavior first (an existing spec
  property, or a characterization test committed before the change) and say which in the PR. A
  green type check or a tool's refactor is not evidence. One refactoring per commit.
- **same contract**: new implementation, same spec; properties, laws and contracts must still pass.
- **bug fix**: unchanged outside the defect; show a test failing first ([Tests](#tests)).
- **new behavior**: needs a spec change in `specs/` and a contract change in `contracts/`, which only a human approves.

## Tests

- Prove every change in the PR: a command, a temporary test, or before and after output. Proof is
  not automatically a permanent test. Adding none is a normal result; say so and why.
- Keep a new test only if you can finish this line in the PR: "Fails when ___, which types, lint
  and existing tests miss, and which would hurt a user or their data." Evidence that a spec row or
  a rule in this file asks for always stays.
- Always keep one regression test for bugs in login, permissions, secrets, money, data loss,
  migrations, stored formats, parsing or concurrency.
- Take expected values from the spec, the issue or a hand calculation, never from what the code
  returns. If spec and code disagree, report it. Don't pin today's behavior, except to guard a
  refactor (equivalence); that test leaves with the refactor unless it earns its place above.
- Extend the nearest test first. A new row must take a different branch or boundary. A new test
  file needs a reason in the PR.
- Never delete, skip, loosen or slow-list a test to get green. Leave it red, say why, and go on
  with other work. Remove existing tests only in a cleanup PR that names what still covers each one.

## Rules the gate enforces

- Lint: `ruff.toml` (explicit rule groups); format: `ruff format`. A suppression names the rule and
  a reason: `# noqa: S101 -- why`, never a bare `# noqa`.
- Types: basedpyright `recommended` (every rule, warnings fail) with `reportAny` and
  `reportExplicitAny`: no `Any`, written or inferred. Exhaustive `match` is required.
- Architecture: `.importlinter`. `ledger.core` imports nothing from the shell, the CLI, Pydantic,
  or any I/O, clock, randomness, OS or network module; layers go cli, http and replay-check → shell → core.
- Spec evidence: every invariant row in `specs/*.md` names a test, law or contract that exists
  (pending only while the spec is `draft` or the row is `pending:`), defined once and cited by one
  spec; every spec has `replay-matches`.
- Spec EARS (`tools/spec_ears.py`): every `R<n>` row in `specs/*.md` is one EARS sentence with
  exactly one SHALL and no weak word; a spec has at most three `[NEEDS CLARIFICATION` markers, and
  none once approved.
- Tidy (`tools/tidy.py`): files ≤ 800 lines; suppressions give a reason; to-dos name an issue; no
  commented-out code; no change-history comments; module constants have a docstring; the guard
  config stays; `tools/` uses the standard library only; no assertion that is always true; no
  mocks in `tests/core` (the core is pure: call it); doc and plan paths exist; a `Tier: cheap` plan
  has Allowed files, Stop conditions and a Done when line per step; no invisible characters; agent,
  editor and git hooks run only allowed commands; this file is at most 200 lines ([why](docs/test-quality.md)).
- Supply chain: `uv.lock` is used with `--locked` everywhere; `uv.toml` refuses releases younger
  than 7 days; pip-audit checks every locked package; every package's licence is on the allow-list
  (`licences`); zizmor checks the workflows (`workflows`). CI also runs gitleaks on each change.

## Write code like this

Why: [functional patterns](docs/functional-patterns.md), [code quality](docs/code-quality.md); a new
domain: [domain modeling](docs/domain-modeling.md). Load the skill (`.claude/skills/`) first: business
logic, `decider-core`; an issue into a draft spec, `spec-interview`; a spec PR, `spec-review`; a
plan, `write-plan`; an alert or incident, `incident-rca`.

- Every domain is event-sourced: state is a fold of events (required; this template is not for CRUD).
- The core stays pure: `decide(state, command) -> events | error`, `evolve(state, event) -> state |
  error`. Time, ids and randomness come in as arguments.
- Make wrong states unrepresentable: frozen dataclasses joined in unions, value types (ids
  included) that validate in `__post_init__`, never `NewType` in the core.
- Business outcomes are returned values with stable codes, never exceptions. No bare or broad
  `except`; catch the specific error at the boundary that expects it.
- Parse untrusted input at the edge with strict Pydantic (`src/ledger/cli.py`), never in the core.
- Names follow PEP 8 and say what a thing is; no `Manager`, `Service`, `Helper`, `Util`.
- Before writing a function, search for one that already does it and reuse it.
- Don't refactor code the task doesn't need; keep the diff to the change you were asked for.
- No feature flags or toggles of any kind for new behavior unless the owner explicitly asks; ship
  small and tested, revert to roll back. If you think a flag is needed, say why and ask.
- When a check fails, fix the code, never delete the behavior it caught; once green, reread the diff.
- Size limits are prompts to look, not targets. Extract a function only when it has a real name
  and one job; no one-line forwarders, no `part_two` helpers ([why](docs/code-quality.md)).

## Context

- One task per session and a fresh session per PR; never carry a session across PRs.
- For a multi-step task, write `plans/<issue>-<slug>.md` first ([plans/README.md](plans/README.md));
  update its Progress section before a compaction or handoff; at the end, check the diff against it.
- Write the plan for the tier that will implement it: less detail for frontier, more for cheap.
- Explore in a subagent that returns at most about 2,000 tokens. Few MCP servers; prefer CLI tools.
- Don't edit `AGENTS.md`, `CLAUDE.md` or `.claude/` mid-session: it breaks the prompt cache.
- After two red gate runs in a row on one PR, stop, write the handoff in the plan, and re-plan.

## Comments

- **No comment by default**, except a local, non-obvious reason the code can't express. Every other
  "why" has a checked home: specs, contracts, ADRs, commit messages, names, types and tests.
- Describe the **end state**, never the journey; no "added", "changed", "previously", "now uses".
- Public modules, classes and functions get a docstring: what it does, returns and rejects.
- Never keep two values in sync with a comment ("same as X"); give the value one home and import it.

## Owner-approved zones

- `contracts/` and `specs/`: draft changes only for **new behavior**, and only after the owner
  approves the edit (the session asks). A failing contract means the code changed behavior; fix the
  code, don't edit the contract.
- Stored data and the API: `migrations/`, `contracts/api/`, `contracts/events/`,
  `src/ledger/core/upcast.py`, and `copier.yml` in the template repository. Migrations and the
  event corpus are append-only (tidy checks it); edits ask the owner first.
- Dependencies and gates: `pyproject.toml`, `tools/`, `.claude/`, and the skill evals in `evals/`.
  Edits ask the owner first; so do `uv add`, `uv lock` and `uv remove`.
- The laws and the proved model: `tests/laws.py` and `verification/`. Edits ask the owner first.
  You may fix a proof step; never weaken a theorem's statement or a law, strengthen a
  precondition, add an axiom or `sorry`, or switch a check off.
- Agent config and bot policy: `AGENTS.md`, `CLAUDE.md`, `.mcp.json`, `.codex/`, `.gemini/`,
  `.cursor/`, `.vscode/`, `renovate.json` and `.pre-commit-config.yaml` (git hooks), with `.claude/` above. Attacks arrive through these
  files ([docs/security.md](docs/security.md)); edits ask the owner first.

## No-go zones (only a human changes these)

- `.github/`, `ruff.toml`, `pyrightconfig.json`, `.importlinter`, `uv.toml`, `uv.lock`,
  `.python-version`.
- Merging PRs and changing repository settings (`gh pr merge`, `gh repo edit` are denied).
- Never weaken a gate, a property, a law or a contract to make a change pass.
- Never edit shipped code, a reference rule or an assumption just to make a proof pass; say in the
  PR which inputs now behave differently.

## Git

- Stage only the files you changed. Never `git add -A` or `git add .`, never force-push, never `--no-verify`.
- Git hooks (`.pre-commit-config.yaml`) are installed by humans, once per clone, with `just hooks`.
  Agents never install, skip or edit hooks; a failing hook means fix the change. CI is the gate.
- Never delete a file you didn't create without asking.

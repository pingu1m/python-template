# AGENTS.md

A Python project built so that agent-written changes arrive with machine-checked evidence. The
example domain is a small event-sourced ledger; the shape (pure core, thin shell, human-owned
contracts) is the point. Read [ARCHITECTURE.md](ARCHITECTURE.md) for the codemap and
[docs/README.md](docs/README.md) for the engineering manual (how changes are verified and merged).

## The gate

```bash
uv sync --locked                          # the locked environment (Python 3.14, every dev tool)
uv run python -m tools.gate ci            # every gate CI runs; must pass before you say "done"
uv run python -m tools.gate evidence      # the same gates, plus target/evidence/evidence.json
uv run python -m tools.gate --help        # the single checks: tidy, spec-evidence, mutants
```

The gate takes a few seconds. Run it once per feature or milestone; the hooks cover each edit.
For a multi-step task, write the plan to a file first; at the end, check the diff against it.
Policies: [skills](docs/agent-setup.md#skills), [delivery metrics](docs/delivery-metrics.md).

## While iterating

```bash
uv run pytest tests/core -x               # one area of tests
uv run ruff check . && uv run basedpyright
uv run lint-imports                       # architecture contracts
```

## After X, run Y

| After you… | Run |
|---|---|
| change `src/ledger/core` | `uv run pytest tests/core`; CrossHair searches the laws in CI (local: `uv run --group symbolic crosshair check --analysis_kind=asserts tests/laws.py`) |
| change a ledger rule | it's a spec change: update `specs/`, `contracts/` and `verification/lean-model` (all owner-approved) first |
| change `src/ledger/shell` | `uv run pytest tests/shell` (includes the concurrency simulation) |
| finish a change to `src/` | `uv run --group mutation python -m tools.gate mutants main` (CI runs it on PRs) |
| add a module | keep it in a layer of `.importlinter` and add it to the codemap in `ARCHITECTURE.md` |
| need a new dependency | **stop and ask**: propose the package, its PyPI link and why the standard library or existing deps don't do |

## Declare the relation of every change

Every PR says which one it is (the PR template asks):

- **equivalence**: a refactor; behavior must not change. Pin behavior first (an existing spec
  property, or a characterization test committed before the change) and say which in the PR. A
  green type check or a tool's refactor is not evidence. One refactoring per commit.
- **same contract**: new implementation, same spec; properties, laws and contracts must still pass.
- **bug fix**: unchanged outside the defect; add a failing test first.
- **new behavior**: needs a spec change in `specs/` and a contract change in `contracts/`, which only a human approves.

## Rules the gate enforces

- Lint: `ruff.toml` (explicit rule groups); format: `ruff format`. A suppression names the rule and
  a reason: `# noqa: S101 -- why`, never a bare `# noqa`.
- Types: basedpyright `recommended` (every rule, warnings fail) with `reportAny` and
  `reportExplicitAny`: no `Any`, written or inferred. Exhaustive `match` is required.
- Architecture: `.importlinter`. `ledger.core` imports nothing from the shell, the CLI, Pydantic,
  or any I/O, clock, randomness, OS or network module; layers go cli → shell → core.
- Spec evidence: every invariant row in `specs/*.md` names a test, law or contract that exists, and
  every spec has `replay-matches`.
- Tidy (`tools/tidy.py`): files ≤ 800 lines; suppressions give a reason; to-dos name an issue; no
  commented-out code; no change-history comments; module constants have a docstring; the guard
  config stays; `tools/` uses the standard library only; no assertion that is always true; no
  mocks in `tests/core` (the core is pure: call it). Why: [docs/test-quality.md](docs/test-quality.md).
- Supply chain: `uv.lock` is used with `--locked` everywhere; `uv.toml` refuses releases younger
  than 7 days; pip-audit checks every locked package.

## Write code like this

The why behind these rules: [docs/functional-patterns.md](docs/functional-patterns.md) and
[docs/code-quality.md](docs/code-quality.md). Adding business logic? Load the `decider-core` skill
(`.claude/skills/decider-core/`) first.

- Every domain is event-sourced: state is a fold of events (required; this template is not for CRUD).
- The core stays pure: `decide(state, command) -> events | error`, `evolve(state, event) -> state |
  error`. Time, ids and randomness come in as arguments.
- Make wrong states unrepresentable: frozen dataclasses joined in unions, value types with checked
  operations, `NewType` ids.
- Business outcomes are returned values with stable codes, never exceptions. No bare or broad
  `except`; catch the specific error at the boundary that expects it.
- Parse untrusted input at the edge with Pydantic in strict mode (`src/ledger/cli.py`); the core
  only sees valid values.
- Every invariant in `specs/` has a property or law.
- Names follow PEP 8 and say what a thing is; no `Manager`, `Service`, `Helper`, `Util`.
- Before writing a function, search for one that already does it and reuse it; agents measurably
  re-implement existing logic.
- Don't refactor code the task doesn't need; keep the diff to the change you were asked for.
- When a check fails, fix the code, never delete the behavior that triggered it. After a fix turns
  the gate green, reread the diff for removed behavior.
- Size limits are prompts to look, not targets. Extract a function only when it has a real name
  and one job; no one-line forwarders, no `part_two` helpers ([why](docs/code-quality.md)).

## Comments

- **No comment by default.** A comment is only for a local, non-obvious reason the code can't
  express. Every other "why" has a checked home: specs, contracts, ADRs, commit messages, names,
  types and tests.
- Describe the **end state**, never the journey; no "added", "changed", "previously", "now uses".
- Public modules, classes and functions get a docstring that is their contract: what it does, what
  it returns, what it rejects. Private helpers usually need none.
- Never commit commented-out code; delete it (git remembers).
- Never keep two values in sync with a comment ("same as X"); give the value one home and import it.

## Owner-approved zones

- `contracts/` and `specs/`: draft changes only for **new behavior**, and only after the owner
  approves the edit (the session asks). A failing contract means the code changed behavior; fix the
  code, don't edit the contract.
- Dependencies and gates: `pyproject.toml`, `tools/`, `.claude/`, and the skill evals in `evals/`.
  Edits ask the owner first; so do `uv add`, `uv lock` and `uv remove`.
- The laws and the proved model: `tests/laws.py` and `verification/`. Edits ask the owner first.
  You may fix a proof step; never weaken a theorem's statement or a law, strengthen a
  precondition, add an axiom or `sorry`, or switch a check off.

## No-go zones (only a human changes these)

- `.github/`, `ruff.toml`, `pyrightconfig.json`, `.importlinter`, `uv.toml`, `uv.lock`,
  `.python-version`.
- Merging PRs and changing repository settings (`gh pr merge`, `gh repo edit` are denied).
- Never weaken a gate, a property, a law or a contract to make a change pass.

## Git

- Stage only the files you changed. Never `git add -A` or `git add .`, never force-push, never `--no-verify`.
- Never delete a file you didn't create without asking.

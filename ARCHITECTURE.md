# Architecture

## Codemap

| Module | Layer | Job (one sentence) | Must not import |
|---|---:|---|---|
| `src/ledger/core` | 1 | The pure decision core: commands in, events out, state folded from events. | `ledger.shell`, `ledger.cli`, Pydantic, any I/O, clock, randomness, OS or network module |
| `src/ledger/shell` | 2 | The imperative shell: load history, ask the core, append events. Owns every effect. | `ledger.cli` |
| `src/ledger/cli.py` | 3 | A thin entrypoint (`ledger`) that parses JSON lines strictly and calls the shell. | — |
| `tools/` | — | The project's tooling: the gate, tidy, spec-evidence, evidence, the skill-eval grader. | Anything outside the standard library |
| `evals/` | — | Fixed task sets for the in-house skills, graded offline by `tools/skill_eval.py`. | — |

Layers and core purity are enforced by Import Linter from `.importlinter`; `tools/tidy.py` keeps
`tools/` on the standard library.

| Inside the core | Holds |
|---|---|
| `money.py` | `Amount`: minor units in `0..=2^64-1`, checked arithmetic |
| `command.py`, `event.py` | The command and event unions; `CommandId` |
| `errors.py` | Rejections as values, each with a stable `code`; `UnexpectedEvent` for corrupt history |
| `account.py` | `Status`, `Account`, `decide`, `evolve`, `replay` |
| `outcome.py` | `describe`: an outcome in the contract scenarios' vocabulary |
| `summary.py` | `AccountSummary`, `project`, `catch_up`: a read model folded from the log, with its tracking position |

## What the import contracts can and can't see

Checked by planting each import in `ledger.core` and running `lint-imports` (import-linter 2.17,
grimp 3.20). To repeat the check on a copy of the repository, point `PYTHONPATH` at the copy's
`src/`: with an editable install, `lint-imports` analyses the installed package, not the files in
the current directory, and reports a planted import as kept.

| In the core | Caught by |
|---|---|
| `import os`, also inside a function, a `try` block or `if TYPE_CHECKING:` | the core-is-pure contract |
| `import importlib` / `from importlib import import_module` | the core-is-pure contract (`importlib` is forbidden) |
| `import builtins` | the core-is-pure contract (`builtins` is forbidden) |
| a bare `__import__("os")`, `exec`, `eval`, `compile` | not the contracts: no import statement exists. `tests/core/test_purity.py` scans the core's syntax tree for them |
| an allowed third-party package that itself imports `os` | nothing. Import Linter treats each external package as one node and never analyses its imports; keep the core's third-party imports at zero |

`TYPE_CHECKING` imports stay in the graph because `exclude_type_checking_imports` is off (Grimp's
default). Keep it off: Tach ignores those imports by default and Grimp, when asked to drop them,
finds the guard by syntax alone. A stale `ignore_imports` entry fails the run, because
`unmatched_ignore_imports_alerting` defaults to `error`.

**Why Import Linter.** Of the four Python options compared in late 2026, it is the one with
contracts as reviewed config, a CLI the gate can run, and the contract types this layout needs
(layers, forbidden, independence, protected, acyclic_siblings, private_modules). Tach is Rust-based
and says it does not support dynamic string-path imports. pytest-archon and PyTestArch write rules
as pytest tests instead. The comparison and its sources:
[docs/sources.md](docs/sources.md#architecture-enforcement).

When a second domain arrives, add an `independence` contract between the domain cores, and
consider `protected` for a port module that only shell adapters may import.

## Invariants

The approved invariants live in [`specs/ledger.md`](specs/ledger.md). Each one names the evidence
that checks it: a property, a law (Hypothesis in the gate, CrossHair in CI), the concurrency
simulation or a contract scenario.

## Why this shape

See [ADR 0001](docs/adr/0001-functional-core.md) and
[the functional patterns](docs/functional-patterns.md). In short: when decisions live in pure,
total functions over small immutable types, most changes can be checked by machines (types,
properties, contracts, symbolic search, mutation), so humans review specifications instead of
diffs.

## Evidence

`uv run python -m tools.gate evidence` writes `target/evidence/evidence.json`: the commit and tree,
Python and uv versions, the lockfile, the git ids of the human-owned policy files, and every
gate's result. CI's last job (`evidence`) writes `target/evidence/bundle.json`: that file's digest
plus every CI job's result for the same commit. CI uploads both and, on public repositories, signs
them with GitHub artifact attestations.

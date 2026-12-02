# Architecture

## Codemap

| Module | Layer | Job (one sentence) | Must not import |
|---|---:|---|---|
| `src/ledger/core` | 1 | The pure decision core: commands in, events out, state folded from events. | `ledger.shell`, `ledger.cli`, Pydantic, any I/O, clock, randomness, OS or network module |
| `src/ledger/shell` | 2 | The imperative shell: load history, ask the core, append events. Owns every effect. | `ledger.cli` |
| `src/ledger/cli.py` | 3 | A thin entrypoint (`ledger`) that parses JSON lines strictly and calls the shell. | — |
| `tools/` | — | The project's tooling: the gate, tidy, spec-evidence, evidence. | Anything outside the standard library |

Layers and core purity are enforced by Import Linter from `.importlinter`; `tools/tidy.py` keeps
`tools/` on the standard library.

| Inside the core | Holds |
|---|---|
| `money.py` | `Amount`: minor units in `0..=2^64-1`, checked arithmetic |
| `command.py`, `event.py` | The command and event unions; `CommandId` |
| `errors.py` | Rejections as values, each with a stable `code`; `UnexpectedEvent` for corrupt history |
| `account.py` | `Status`, `Account`, `decide`, `evolve`, `replay` |
| `outcome.py` | `describe`: an outcome in the contract scenarios' vocabulary |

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
gate's result. CI uploads it and, on public repositories, signs it with a GitHub artifact
attestation.

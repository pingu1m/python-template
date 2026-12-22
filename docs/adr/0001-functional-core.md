# ADR 0001: A pure functional core, an imperative shell, and human-owned contracts

- **Status:** accepted
- **Date:** 2026-12-02

## Context

Most changes to this codebase are written by AI agents, at a volume where a human cannot read every
diff. Review has to move from reading code to checking evidence, and the codebase has to make that
evidence cheap to produce. Python can't prove much by itself, so the structure has to do more of the
work than it does in the Rust template.

## Decision

1. **Decider core, event-sourced.** Business decisions live in `src/ledger/core` as pure, total
   functions: `decide(state, command) -> events | error` and `evolve(state, event) -> state |
   error`, with `replay` folding the stored history. The core imports no I/O, clock, randomness or
   OS module (Import Linter).
2. **Imperative shell.** `src/ledger/shell` owns every effect behind `Protocol`s, so tests and
   simulations run the real logic with in-memory backends.
3. **Types make wrong states unrepresentable:** frozen dataclasses joined in unions, checked value
   types, checked id types; basedpyright in `recommended` mode with no `Any` and exhaustive `match`.
4. **Errors are values** with stable codes; the boundary parses input strictly (Pydantic).
5. **Human-owned intent.** `specs/` holds approved specifications and `contracts/` holds executable
   acceptance scenarios, shared with the Rust template. Agents read both and never change them
   without the owner.
6. **Evidence per change:** unit tests, Hypothesis properties and laws, contract scenarios and a
   concurrency simulation in the gate; mutation testing on changed files (after the merge, [ADR 0003](0003-lighter-landing.md)); CrossHair as
   non-blocking symbolic search; a differential test against a proved Lean model
   (`verification/lean-model/`, the `lean` job); an evidence file bound to the commit.
7. **Proofs live outside Python.** The example's laws are proved about a Lean model and Python is
   checked against it; a rule that needs a proof about shipped code moves to a Rust core (PyO3).

## Consequences

- Agents can change implementations freely inside the approved contracts; changing behavior means a
  spec change a human approves.
- The core is small and dependency-free, so CrossHair can explore it and it could move to Rust
  without changing its shape.
- Some code is more verbose than an exception-based, mutable design would be. That is the price of
  checkability.
- The evidence is weaker than the Rust template's: sampled and searched, not proved. The docs say
  so wherever it matters.

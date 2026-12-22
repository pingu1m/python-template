# ADR 0003: Mutation testing and long searches run after landing

- **Status:** accepted
- **Date:** 2026-12-22
- **Deciders:** the owner
- **Enforced by:** `.github/workflows/ci.yml` and `verify-main.yml` (what runs when),
  `scripts/dev/` (the slow lane, the quick checks after a rebase, the second OS), a test in
  `tests/tools/test_checks.py`, and [landing.md](../landing.md) for review

## Context

Every check ran while a change waited to land. Mutation testing took most of the time, a second
full run followed every rebase, and review could go on over small findings. Where the friction cost
more than it found, the rules are adjusted; what protects data, consent, access and stored formats
is not.

## Decision

The landing rules are in [landing.md](../landing.md). In CI, mutation testing, CrossHair and the
Lean spec mutation leave the pull request and run after the merge. `verified` moves when `ci.yml`
passes on main; `mutants` runs beside it.

## Consequences

- A change can land that a surviving mutant or a counterexample later rejects. It is fixed forward.
- A surviving mutant no longer holds a deploy.

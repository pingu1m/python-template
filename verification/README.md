# Verification

`lean-model/` is the example's Lean 4 reference model: the rules of `specs/ledger.md` over natural
numbers, eight kernel-checked theorems (`LedgerModel/Proofs.lean`), a witness for each theorem's
hypotheses (`LedgerModel/Witnesses.lean`) and an executable oracle (`Main.lean`).
`tests/core/test_lean_oracle.py` runs the Python core and the `contracts/ledger/*.scenario` files
against the oracle. `spec-mutants.sh` checks that deliberately wrong models break a theorem. CI's
`lean` job builds the model, rejects `sorry` and non-standard axioms (`check-axioms.sh`), runs the
spec mutants and runs that test. [TRUSTED-BASE.md](TRUSTED-BASE.md) says what each check proves,
about what, trusting what.

A project made from the template gets the Lean files here only when it answers Copier's
`formal_model` question yes; `TRUSTED-BASE.md` ships either way
([ADR 0002](../docs/adr/0002-formal-model-opt-in.md)).

In the template, `lean-model/`, `check-axioms.sh` and `spec-mutants.sh` are copies of the Rust
template's (pingu1m/rust-template), so this repository stays self-contained; they differ only in
the oracle's reset line (`Main.lean`). Both templates implement the same spec and the same
scenario files; when the example's spec changes, change the model in both and diff the two
directories. A project that replaces the example owns its model, which then matches neither
template.

```bash
cd verification/lean-model && lake build && ../check-axioms.sh AxiomCheck.lean && cd ../..
verification/spec-mutants.sh
uv run pytest tests/core/test_lean_oracle.py -v
```

## Rewriting the model for your domain

- **Write the spec's constants and helpers out in `contractTable`.** Every limit and every helper
  the spec states (a cap, a horizon in days, the week a date falls in) appears in `contractTable`
  as a literal or as the formula itself, never as the model's named constant or function. A spec
  mutant that changes the constant then changes `decide` but not `contractTable`, so
  `decide_matches_the_spec` breaks; through the shared name, both would move together and the
  mutant would survive.
- **One spec mutant per branch.** Write at least one mutant for each branch of `decide` and of
  `evolve` in `spec-mutants.sh`, with the input that kills it in its comment. When no theorem
  kills a branch's mutant, add a theorem, or list the branch under "does not cover" in
  [TRUSTED-BASE.md](TRUSTED-BASE.md). The mutants are only as strong as the theorem set.
- **The oracle test is domain code too.** `tests/core/test_lean_oracle.py` needs three parts
  rewritten with the model: the command generator (`_command`, at the edges of each rule, such as
  dates spread over several weeks), `render`, which writes a command in the oracle's input format,
  and the deliberately broken core its last test must catch. Its docstring's "the Rust template's
  generator, with the same seed" stops being true; say what the new generator covers instead.
- **When a proof breaks.** These repairs covered most breaks in a test project's rewrite (Lean
  4.36):
  - `simp_all` leaves an `if` on a `Nat` comparison it can't decide: give it the condition, proved
    by `omega`: `simp [f, show ¬ (used + units > cap) by omega]`, or rewrite the `if` with
    `rw [ite_eq_right (by omega)]` (condition false) or `rw [ite_eq_left (by omega)]` (condition
    true).
  - `if_neg`, `if_pos` and `ite_cond_eq_false` are deprecated in 4.36 and warn; use the
    `ite_eq_right` / `ite_eq_left` forms above.
  - A goal that holds for different reasons on each side of a zero (`units = 0`): split first,
    `by_cases h : units = 0 <;> simp [h] <;> omega`.
  - `0 < n` from `n ≠ 0`: `omega`, or `Nat.pos_iff_ne_zero.mpr h`.
  - A case split that leaves goals of mixed shapes: `split <;> first | rfl | omega`.

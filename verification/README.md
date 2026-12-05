# Verification

`lean-model/` is the ledger's Lean 4 reference model: the rules of `specs/ledger.md` over natural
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

`lean-model/`, `check-axioms.sh` and `spec-mutants.sh` are byte-for-byte the same as in the Rust
template (pingu1m/rust-template), so this repository stays self-contained. Both templates implement
the same spec and the same scenario files; when the spec changes, change the model in both and diff
the two directories.

```bash
cd verification/lean-model && lake build && ../check-axioms.sh AxiomCheck.lean && cd ../..
verification/spec-mutants.sh
uv run pytest tests/core/test_lean_oracle.py -v
```

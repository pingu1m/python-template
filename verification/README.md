# Verification

`lean-model/` is the ledger's Lean 4 reference model: the rules of `specs/ledger.md` over natural
numbers, six kernel-checked theorems (`LedgerModel/Proofs.lean`) and an executable oracle
(`Main.lean`). `tests/core/test_lean_oracle.py` runs the Python core against the oracle. CI's
`lean` job builds the model, rejects `sorry` and non-standard axioms (`check-axioms.sh`), and runs
that test.

The model is a copy of the Rust template's `verification/lean-model/` (pingu1m/rust-template at
`29e5444`), with only its comments changed to name the Python core, so this repository stays
self-contained. Both templates implement the same spec and the same scenario files; when the spec
changes, change the model in both and diff the two directories.

```bash
cd verification/lean-model && lake build && ../check-axioms.sh AxiomCheck.lean && cd ../..
uv run pytest tests/core/test_lean_oracle.py -v
```

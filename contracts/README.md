# contracts/

Human-owned acceptance contracts. This is where the project's intended behavior is written down in
a form the machine can check.

- **Agents read these files and change them only with the owner's say-so.** `.claude/settings.json`
  makes the agent ask before any edit here, and `.github/CODEOWNERS` requires the owner's review of
  any PR that changes them.
- A failing contract means the code changed behavior. Fix the code, or open a **new behavior** PR
  that changes the contract on purpose and says why.
- Every contract is linked from its spec package in `specs/`.
- The scenario format is shared with the Rust template, so the same file checks both cores.

| Contract | Spec | Checked by |
|---|---|---|
| `ledger/*.scenario` | `specs/ledger.md` | `tests/core/test_contracts.py`, `replay-check` in the gate |
| `api/ledger.openapi.json` | the HTTP shell (`src/ledger/http`) | the `openapi` gate: the served document must equal this file |
| `events/ledger/v1/*.json` | the stored event format ([events/README.md](events/README.md)) | `tests/shell/test_corpus.py`, `replay-check` in the gate; append-only (tidy) |

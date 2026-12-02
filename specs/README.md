# specs/

Approved specification packages: the human-owned meaning of the system. One file per domain.

Each package has: owner, status and version; the contract; every invariant with the evidence that
checks it (property, law, simulation, contract scenario); examples and counterexamples; assumptions.

Agents may draft changes here only when the owner approves the edit in the session; CODEOWNERS
requires the owner's review on the PR. To change behavior, open a **new behavior** PR that edits the
spec and the matching `contracts/` scenario together, and explain the change. Spec changes are the
main thing a human reviews in this repository. `uv run python tools/gate.py spec-evidence` fails if
an invariant names evidence that doesn't exist, or if `replay-matches` is missing.

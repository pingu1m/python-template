# Spec package: ledger

- **Owner:** @pingu1m
- **Status:** approved
- **Version:** 4 (2026-12-05): the rejection and retry rules are also stated as EARS requirement
  rows; no meaning changed. Version 3 (2026-12-02): adds the account summary read model and its
  two invariants
- **Implemented by:** `src/ledger/core`

This is the human-approved meaning of the ledger. Agents implement and check against it; they never
change it. A change here is a **semantic change** and needs the owner's review. The Rust template
(`pingu1m/rust-template`) implements the same spec and runs the same contract scenarios.

## Contract

An account is `Unopened`, `Open { balance }` or `Closed`. Every command carries a client-chosen id,
used as an idempotency key; ids are unique per account but need not arrive in order.

| Command | Allowed when | Effect | Rejected with |
|---|---|---|---|
| `open` | unopened | becomes open with balance 0 | `already-open`, `account-closed` |
| `deposit N` | open, N > 0, balance + N ≤ 2^64 − 1 | balance += N | `not-open`, `zero-amount`, `balance-overflow`, `account-closed` |
| `withdraw N` | open, N > 0, N ≤ balance | balance −= N | `not-open`, `zero-amount`, `insufficient-funds`, `account-closed` |
| `close` | open, balance = 0 | becomes closed | `not-open`, `non-zero-balance`, `account-closed` |

A command whose id already produced events is a **no-op** (safe retry). A rejected command records
nothing, so retrying it decides again.

**Why version 2:** version 1 treated any id lower than the last accepted one as already processed.
The shell's concurrency simulation showed that two clients racing could then lose a command
silently: one client's lower id lands after the other's higher id and is reported as a no-op
although it was never applied.

## Requirements

The contract table above in EARS form, one behavior per row, for the rules an implementer most
often gets wrong.

| Id | Requirement (EARS) | Evidence |
|---|---|---|
| `R1` | IF a command arrives that its contract-table row does not allow THEN THE SYSTEM SHALL reject it with a code from that row's Rejected with column | test `test_every_rejection_has_its_code` |
| `R2` | WHEN a command arrives whose id already produced events THE SYSTEM SHALL decide it as a no-op with no new events | test `test_an_applied_command_id_is_a_no_op` |
| `R3` | IF a command is rejected THEN THE SYSTEM SHALL append no event to the stored history | test `test_a_rejected_command_appends_nothing` |
| `R4` | WHILE the account is closed, WHEN any command arrives THE SYSTEM SHALL reject it with `account-closed` | test `test_a_closed_account_rejects_everything` |

## Invariants and the evidence for each

| Id | Invariant | Evidence |
|---|---|---|
| `conservation` | balance = accepted deposits − accepted withdrawals, never below zero | property `test_balance_is_deposits_minus_withdrawals` |
| `withdraw-conserves` | an accepted withdrawal lowers the balance by exactly N | law `withdraw_conserves_value` (Hypothesis in the gate, CrossHair in CI) |
| `deposit-conserves` | an accepted deposit raises the balance by exactly N | law `deposit_conserves_value` (Hypothesis in the gate, CrossHair in CI) |
| `replay-matches` | replaying the stored events reproduces the live state | property `test_replaying_the_log_reproduces_the_state` |
| `idempotent-retry` | re-sending a command that produced events changes nothing | property `test_retrying_an_applied_command_is_a_no_op` |
| `no-lost-commands` | under any interleaving of concurrent clients, every command reported applied is stored exactly once, on the history it was decided on, and the history replays | simulation `test_concurrent_clients_never_lose_or_duplicate_commands` |
| `decide-matches-spec` | for every status and command, the outcome is exactly the one in the contract table | law `decide_matches_the_spec` (Hypothesis in the gate, CrossHair in CI); differential test `test_python_core_agrees_with_the_lean_model` against the proved Lean model in `verification/lean-model` (CI's lean job) |
| `accepted-events-replay` | every event the rules accept can be applied | law `accepted_events_always_replay` (Hypothesis in the gate, CrossHair in CI) |
| `closed-is-final` | nothing is recorded after `closed` | property `test_nothing_follows_a_close` |
| `error-codes` | rejection codes are stable | contract `contracts/ledger/basic.scenario` |
| `projection-matches-replay` | the account summary, folded from the log, agrees with the replayed account: deposits − withdrawals = balance, and closed iff the account is closed | property `test_the_summary_matches_the_replayed_account` |
| `projection-resumes` | a summary resumed from any tracking position, or caught up twice, equals one uninterrupted pass | properties `test_resuming_from_any_position_gives_the_same_summary`, `test_catching_up_again_changes_nothing` |

## Examples and counterexamples

The executable examples are in `contracts/ledger/basic.scenario`. Counterexamples that must stay
rejected: withdrawing more than the balance, closing with money left, any change after close,
zero-amount moves.

## Assumptions

- Amounts are whole minor units from 0 to 2^64 − 1 (Rust's `u64`); currencies and rounding are out
  of scope. Python integers are unbounded, so `Amount` enforces the range itself.
- One account per event stream; concurrency is handled by the store's optimistic length check
  (`EventStore.append` in `src/ledger/shell/store.py`).
- All evidence here is sampled or searched, not proved: Hypothesis tries generated inputs and
  CrossHair explores paths symbolically within a time box. The Rust template proves the same laws
  with Kani; see `docs/deeper-verification.md` for the Python proof boundary.
- The set of applied ids grows with the account's history; bounding it (for example, a retry
  window) would be a future spec change.

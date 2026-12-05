#!/usr/bin/env bash
# Spec mutation: are the theorems strong enough to notice a wrong model?
#
# Each mutant is a small, deliberate break of one spec rule in a scratch copy of
# `lean-model/LedgerModel/Model.lean`. The script builds the theorems (`LedgerModel.Proofs`, not
# the witnesses or the oracle) on each copy and fails if any mutant still builds, because then every
# theorem also holds for a model that breaks the spec. A mutant dies when its proofs stop going
# through. Each one below also names an input that makes a theorem's statement false, so it dies
# because the theorem is false, not because a proof script broke.
#
# Mutants that survive are left out, with the reason, at the bottom.
set -euo pipefail

model_dir="$(cd "$(dirname "$0")/lean-model" && pwd)"
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
rsync -a --exclude .lake "$model_dir/" "$scratch/"
model="$scratch/LedgerModel/Model.lean"
cp "$model" "$scratch/Model.lean.original"

echo "building the unmutated copy"
(cd "$scratch" && lake build >/dev/null)

survivors=0

# mutate <name> <spec invariant it breaks> <text in Model.lean> <replacement>
mutate() {
  local name="$1" invariant="$2" from="$3" to="$4" content
  content="$(cat "$scratch/Model.lean.original")"
  if [[ "$content" != *"$from"* ]]; then
    echo "mutant $name: its target text is no longer in Model.lean; update this script" >&2
    exit 1
  fi
  printf '%s\n' "${content/"$from"/"$to"}" >"$model"
  if (cd "$scratch" && lake build LedgerModel.Proofs >/dev/null 2>&1); then
    echo "SURVIVED  $name (breaks $invariant): every theorem still holds" >&2
    survivors=$((survivors + 1))
  else
    echo "killed    $name (breaks $invariant)"
  fi
}

# withdraw_conserves and accepted_events_apply fail on balance 0, withdraw 1.
mutate withdraw-one-past-balance "withdraw N allowed only when N <= balance" \
  'else if amount > balance then .rejected "insufficient-funds"' \
  'else if amount > balance + 1 then .rejected "insufficient-funds"'

# accepted_events_apply fails on balance 1, close.
mutate close-with-money-left "close allowed only when balance = 0" \
  'if balance = 0 then .accepted (.closed id) else .rejected "non-zero-balance"' \
  '.accepted (.closed id)'

# deposit_conserves fails on balance 0, deposit 1.
mutate deposit-adds-one-more "deposit-conserves" \
  'some (.opened (balance + amount))' \
  'some (.opened (balance + amount + 1))'

# closed_is_final fails on a closed account and any deposit event.
mutate closed-accepts-deposits "closed-is-final" \
  '  | _, _ => none' \
  '  | .closed, .deposited _ _ => some .closed
  | _, _ => none'

# Left out because they survive: the theorems say an accepted command has the right effect, but
# none says which commands must be accepted or which code a rejection carries. The spec states
# those in the contract table and the `error-codes` invariant; the scenario files (run against the
# oracle by `tests/core/test_lean_oracle.py`) and the differential test catch both. Whether to add
# a theorem for them is the spec owner's decision.
# - refuse-full-withdrawal: `amount > balance` becomes `amount ≥ balance`. The edge witness in
#   `Witnesses.lean` also catches it, but no theorem does.
# - wrong-zero-amount-code: withdraw 0 is rejected with "insufficient-funds".

if [ "$survivors" -gt 0 ]; then
  echo "$survivors spec mutant(s) survived: a theorem is missing or too weak" >&2
  exit 1
fi
echo "every spec mutant was killed"

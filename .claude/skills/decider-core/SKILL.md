---
name: decider-core
description: Add a new domain, aggregate or command to the pure core in the decider shape (frozen dataclasses, union types for states, commands, events and errors, decide/evolve/replay, stable error codes) together with its spec rows, Hypothesis properties, laws and contract scenarios. Use when adding business logic to src/<pkg>/core or starting a new domain from this template.
---

# decider-core

The core is checked by machines, not by reading. Keep every change in this shape so the checks keep
working. The why is in `docs/functional-patterns.md`; the worked example is the bank-account example in
`src/ledger/core`.

## 0. Model before code

For a new domain or workflow, follow `docs/domain-modeling.md`: write the domain as text (AND = a
dataclass, OR = a union), cut it into slices (command, view, automation, translation), and check
every field has an origin and a destination. Make illegal states unrepresentable, but keep
*unwanted* states that the outside world can produce representable and resolve them in rules. No
effect libraries, no Reader, no typestate for aggregate state, no `NewType` in the core.

## 1. Spec first (a human approves this part)

New behavior starts as a spec change, not code.

1. Add or change rows in `specs/<domain>.md`: the contract table, and one invariant row per law
   with an `Evidence` column naming, in backticks, the test or law that will check it.
   `uv run python -m tools.gate spec-evidence` fails until those exist.
2. Add or change scenarios in `contracts/<domain>/*.scenario`.
3. These edits need the owner's approval (the session asks; CODEOWNERS enforces it on the PR). Mark
   the PR **new behavior**.

Every domain here is **event-sourced** (required; this template is not for CRUD). The spec must
include a `replay-matches` invariant or the spec-evidence check fails.

## 2. Types

- **State:** one frozen dataclass per lifecycle stage, joined in a union (`Status = Unopened | Open
  | Closed`). Data lives only in the variant where it is valid (`Open(balance)`, never a `closed:
  bool` next to a balance).
- **Values:** a frozen dataclass for every constrained value, ids included, with its check in
  `__post_init__` (`Amount`, `CommandId`) and checked operations that return `X | None`. Never
  `NewType`: it is erased at runtime, so nothing checks it (`tests/core/test_constructors.py`).
- **Commands and events:** frozen dataclasses joined in unions. Every event carries the id of the
  command that caused it. Give commands, events, statuses and errors distinct names.
- **Errors:** a frozen dataclass per rejection, each with a `code: ClassVar[str]`, joined in a
  union. Add codes; never rename or reuse one. Errors are returned, never raised.
- Everything is `frozen=True, slots=True`. No `Any`; basedpyright rejects it.

## 3. Functions

- `decide(account, command) -> tuple[Event, ...] | DomainError`: total; `match` every status and
  command class (basedpyright's `reportMatchNotExhaustive` fails a missing case); an
  already-processed command id returns `()`.
- `evolve(account, event) -> Account | ReplayError`: an impossible event is an error, never ignored.
  `evolve` applies the event's facts and checks only that the event can follow the state (a total
  that would overflow or go negative, a command already applied). It never re-checks a business
  rule (a limit, a cap, a date, a permission): rules belong to `decide`, and stored events were
  accepted under the rules of their day. A rule in `evolve` applies to old history too, so
  tightening it makes stored streams unreplayable.
- `replay(events)`: fold `evolve`, stopping at the first error.
- Time, randomness, ids, rates and permissions come in as arguments. Import Linter forbids `time`,
  `datetime`, `random`, `os`, I/O and network modules in the core; don't work around it. A business
  date is a day number the shell converts from a `date` (`Day` in
  [functional-patterns.md](../../../docs/functional-patterns.md#business-dates)); today's date
  arrives in the command.
- Effects other than storing events: return them as data (a closed union of effect dataclasses)
  for the shell in `src/<pkg>/shell` to perform.

## 4. Evidence (what spec-evidence will look for)

- **Unit tests** in `tests/core/` for each rejection path.
- **Properties** in `tests/core/test_properties.py`, always including:
  - replay of the produced log equals the live state;
  - re-sending processed commands changes nothing;
  - each conservation or bound law from the spec.
- **Laws** in `tests/laws.py` for each per-command rule: leading `assert`s are preconditions, later
  ones are what must hold. Hypothesis samples them in the gate; CrossHair searches them in CI.
  Generate amounts right at the edges (`balance_and_amount` in `tests/strategies.py`): random
  values almost never hit "exactly the balance".
- **Contract scenarios** exercising each error code.
- **The spec table** in `tests/laws.py` (`expected`, owner-approved): transcribe the contract
  table there by hand, never from `decide`, so `decide_matches_the_spec` compares the code with
  the spec.
- **The Lean model**, only in a project made with Copier's `formal_model` (owner-approved): a
  changed rule changes the model, its theorems and its spec mutants too, and the oracle must still
  agree with the Python core. The commands are in the README under `verification/`;
  [deeper-verification.md](../../../docs/deeper-verification.md#the-formal-model-is-opt-in) says
  when a domain should have one.
- If the shell gains concurrency, extend the state machine in `tests/shell/test_simulation.py`.

## 5. Check

```bash
uv run pytest tests/core
uv run python -m tools.gate ci
uv run --group symbolic crosshair check --analysis_kind=asserts tests/laws.py
```

With the Lean model, its oracle tests skip until the model is built; a skip is not a pass. CI's
`lean` job runs them.

Never weaken a spec row, scenario, property, law or theorem to make a change pass. If a law is
wrong, that is a spec change for a human.

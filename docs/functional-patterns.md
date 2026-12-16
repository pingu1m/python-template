# Functional patterns that make agent changes trustworthy

This template uses eight functional programming techniques. Each one turns a kind of agent mistake
into something a machine catches: the type checker, a lint, an architecture contract, a property, a
contract scenario or a symbolic search. Keep them when you replace the bank-account example with your own
domain; [domain-modeling.md](domain-modeling.md) is how to model that domain and where to stop.

Python enforces less than Rust by construction: nothing stops a determined `object.__setattr__` on
a frozen dataclass, and imports can be dynamic. So each technique below names the check that holds
it in place, and the honest gap where there is one.

## 1. Pure functional core, imperative shell

All business decisions live in [`src/ledger/core`](../src/ledger/core) as pure functions:

- `decide(account, command) -> tuple[Event, ...] | DomainError` decides what should happen.
- `evolve(account, event) -> Account | ReplayError` applies one event to the state.
- `replay(events)` folds a whole history into a state.

They do no I/O and read no clock or random numbers, so the same input always gives the same output.
[`src/ledger/shell`](../src/ledger/shell) handles storage and other effects. Import Linter fails
the gate if the core ever imports the shell, Pydantic, or `os`, `sys`, `io`, `pathlib`, `time`,
`datetime`, `random`, `secrets`, `uuid`, `socket`, `http`, `urllib`, `asyncio`, `threading`,
`subprocess`, `sqlite3` or `logging` (see [`.importlinter`](../.importlinter)). It also forbids
`importlib`, `builtins`, `runpy`, `pkgutil` and `ctypes`, which load code by name, and
`tests/core/test_purity.py` rejects a bare `__import__`, `exec`, `eval` or `compile` in the core,
which no import contract can see. [ARCHITECTURE.md](../ARCHITECTURE.md) lists what each check
catches.

**Why it helps:** an agent's change to the core can be checked by calling the function, with no
mocks, timing or network to fake. Mistakes stay local.

### Business dates

`datetime` stays forbidden in the core even though a `date` is a plain value. Import Linter sees
the module as one node, so allowing it would also allow `date.today()`, `datetime.now()`, and
`astimezone()` or a naive `timestamp()`, which read the machine's time zone. So the core holds a
business date (an expiry, the day a cap resets) as a day number, and the shell converts at the
boundary:

```python
@dataclass(frozen=True, slots=True, order=True)
class Day:
    """A calendar date as `date.toordinal()`: 0001-01-01 is day 1, a Monday."""

    number: int

    def week(self) -> int:
        """Weeks since 0001-01-01, each starting on a Monday."""
        return (self.number - 1) // 7
```

- The shell parses with `Day(date.fromisoformat(text).toordinal())` and renders with
  `date.fromordinal(day.number).isoformat()`. Since Python 3.11 `fromisoformat` also accepts
  `20261214` and `2026-W50-1`, so if the API promises `YYYY-MM-DD`, check that shape at the
  boundary first.
- Today's date is an argument like any other time: the shell reads the clock and puts a `Day` in
  the command.
- A rule that needs the month or the year takes it as one more value the shell derives from the
  same `date`. Don't write calendar arithmetic in the core: it breeds mutants that only rare dates
  kill ([test-quality.md](test-quality.md#mutation-testing-mutmut-not-cosmic-ray)).
- The day number is a plain integer, so CrossHair and a Lean model (`Nat`) use it as it is.

## 2. Event sourcing, with state as a fold

The event log is the source of truth, and state is computed by folding events. Replaying the stored
log has to reproduce the live state exactly; `test_replaying_the_log_reproduces_the_state` checks
that on generated histories.

**Why it helps:** every change is an auditable fact, and a bug that corrupts state shows up as a
replay mismatch.

`decide`, `evolve` and an initial state are the *decider* pattern as Jérémie Chassaing defines it.
He also calls the state "just a projection" that makes decisions easier or faster, and returns no
events for a command that finds nothing to do (an idempotent command), which is what `decide` does
for a retried id.

**Read models are folds too.** [`summary.py`](../src/ledger/core/summary.py) projects the same
log into an `AccountSummary` with a tracking `position`: how many events it has folded. The
`eventsourcing` library makes a materialised view reliable by processing events in order, storing
the view's update atomically with a unique tracking record, and resuming from the last one. The
pure half of that is here: `catch_up` skips what the position says it has seen, so a resumed or
repeated catch-up equals one pass (`projection-resumes` in the spec). A real shell stores the
summary and its position in one write.

**Required.** Every domain in a project built from this template is event-sourced, and every spec
package must include a `replay-matches` invariant (the gate's spec-evidence check fails without one).
This template is for domains with real business rules, not CRUD; a plain CRUD service should not
start from it.

## 3. Making illegal states unrepresentable, with algebraic data types

- `Status` is a union of frozen dataclasses: `Unopened`, `Open(balance)` or `Closed`. A balance
  exists only while the account is open, so "a closed account with money" can't be written.
- Commands, events and errors are unions of frozen dataclasses too.
- Every variant is `@final`. Python has no sealed classes (no PEP proposes them; PEP 800's
  `disjoint_base` is about narrowing, not sealing), so a union of final classes is how a closed sum
  type is written. `@final` also stops a subclass from adding state that no `case` sees.
- Every `match` over a union must be exhaustive (basedpyright `reportMatchNotExhaustive`), so adding
  a variant forces every place that handles it to be revisited. Write one `case` per variant. A
  `case _:` hides a new variant from the rule, so use it only where "everything else" is the
  meaning, as for the impossible status–event pairs in `evolve_status`.
- Keep each `match` over a union in a function that returns a value, as the core does. Then a
  missing case is also a "missing return" error, which every checker reports (see the table below).
- Match on the variant and capture its fields (`case Deposited(_, amount):`). Don't nest class
  patterns inside it (`case Err(ValueError()):`): mypy doesn't narrow the outer value through them
  (python/mypy#19081, open).

How the checkers compare, probed on 2026-12-02 (basedpyright 1.40.2 `recommended`; mypy 2.4.1
`--strict --enable-error-code exhaustive-match`; ty 1.0.0):

| A variant, enum member or literal is missing | basedpyright | mypy | ty |
|---|---|---|---|
| in a `match` in a function returning a value | exhaustiveness error | exhaustiveness error | missing return only |
| in a `match` in a function returning `None` | exhaustiveness error | exhaustiveness error | **not reported** |
| before `case _: assert_never(x)` or after an `isinstance` chain | error | error | error |

mypy needs the `exhaustive-match` error code turned on; it is off by default. ty has no
exhaustiveness rule yet, so before moving to it, end any `None`-returning `match` with
`case _: assert_never(x)`, the one form every checker understands (typing council guide,
*Unreachable code and exhaustiveness checking*).

**Why it helps:** a whole class of agent bugs becomes a type error rather than something a test
might miss.

## 4. Value types and smart constructors

- `Amount` checks its range (`0..=2^64-1`, the Rust template's `u64`) when built, and its
  arithmetic goes through `checked_add` and `checked_sub`, which return `Amount | None`. Going
  negative or overflowing can't happen silently. It also rejects a `bool`: `bool` is a subclass of
  `int`, so `Amount(True)` would pass the range check and print as `True`.
- The check lives in `__post_init__`, and `dataclasses.replace` builds its copy through `__init__`,
  so the check runs again on every update, not only on first construction.
- `CommandId` is a class with the same range check, so the type checker rejects an amount where an
  id belongs and no id outside the range the stored format reads back can be built.

**Constrained values get a class, never a `NewType`.** A `NewType` is checked statically only (at
runtime it returns its argument unchanged) and its arithmetic returns the base type: `Cents(5) -
Cents(9)` is the `int` `-4`. It is a name, not a proof (King, *Names are not type safety*), so
`tests/core/test_constructors.py` keeps it, and the `object.__setattr__` and `__new__` tricks that
skip a constructor, out of the core. Use integer minor units for fixed-currency amounts; use
`Decimal` with an explicit quantum when amounts need sub-unit precision. (The money choice is
design reasoning, not a research result.)

**Why it helps:** the type checker rejects `balance - amount` on `Amount`s; there is no `__sub__`.

## 5. Errors as values, with a closed vocabulary

- Business outcomes are returned, never raised. `decide` returns a union, and basedpyright makes
  the caller narrow it before using the events.
- Each error class has a stable `code` (`insufficient-funds`, ...), which the contract scenarios in
  [`contracts/`](../contracts) check, so an agent can't quietly rename or merge error cases.
- Exceptions remain for programming errors (an `Amount` built out of range) and for the boundary
  library's own failures (Pydantic's `ValidationError`, caught by its exact type). Ruff bans bare
  and broad `except` (`E722`, `BLE001`).

## 6. Total, deterministic functions with idempotency built in

`decide` handles every combination of status and command. A command whose id already produced
events returns `()`, so retries are safe by construction. `evolve` returns an error on an
impossible event or a duplicate command instead of ignoring it.

The account is split into a small `Status` (the rules read only this) and an `applied` set (the
idempotency bookkeeping). The rules can then be checked over every status with a handful of inputs,
which is what lets CrossHair report "confirmed over all paths" for them.

**Why it helps:** there's no hidden partial behavior for an agent to trip over;
`test_retrying_an_applied_command_is_a_no_op` and the concurrency simulation check it.

## 7. Algebraic laws as properties

The invariants in the spec package ([`specs/`](../specs/README.md)) are written as laws:

- over generated command histories (Hypothesis): conservation, replay equivalence, idempotent
  retry, nothing after close;
- per command, in [`tests/laws.py`](../tests/laws.py): withdrawals and deposits move exactly the
  amount, the rules equal a transcription of the spec table, accepted events always replay.

The per-command laws are written once and checked two ways: Hypothesis samples them in the gate,
and CrossHair searches them symbolically in CI. Neither is a proof (see
[deeper-verification.md](deeper-verification.md)).

**Why it helps:** pure functions are what make these laws cheap to state and to check.

## 8. Effects behind protocols, as substitutable interpreters

Storage is the `EventStore` `Protocol` with an in-memory implementation. `handle` only loads,
decides and appends, and uses an optimistic length check for concurrency: the decider pattern's
"append only if the stream is still at the version I read", with the length as the version. On a
`Conflict` the caller reloads and decides again. Tests and the simulation
run the real logic against in-memory and deliberately broken stores.

## How each technique is enforced

Guidance (this page, `AGENTS.md`, the `decider-core` skill, the example code) tells agents what to
do. The gates below make the important parts fail when they're ignored; they run after every edit
and before an agent stops (`.claude/hooks/`), and in CI.

| Technique | Enforced by |
|---|---|
| 1. Pure core | Import Linter forbids the shell, Pydantic, dynamic loaders (`importlib`, `builtins`) and I/O, clock, randomness, OS and network modules in `ledger.core`; `test_purity.py` rejects a bare `__import__`/`exec`/`eval`/`compile`; tidy fails if that contract is removed |
| 2. Event sourcing | spec-evidence requires a `replay-matches` invariant, backed by a real test, in every spec package |
| 3. Illegal states unrepresentable | basedpyright `reportMatchNotExhaustive`; `@final` variants; frozen dataclasses (a discipline Python doesn't fully enforce); type design is judged when the spec is approved |
| 4. Value types, checked arithmetic | `Amount` has no arithmetic operators, so the type checker rejects raw `+`/`-`; the type and range checks fail loudly, on `replace` too; `CommandId` checks its range; `test_constructors.py` bans `NewType`, `object.__setattr__` and `__new__` in the core |
| 5. Errors as values | union return types the checker forces callers to narrow; `BLE001`/`E722` ban broad `except`; contract scenarios pin the codes |
| 6. Total functions | exhaustive `match`; `evolve` tests for impossible events; laws over every status and command kind |
| 7. Laws as properties | spec-evidence: every invariant names a test or law that exists; Hypothesis in the gate; CrossHair in CI; mutation testing on PRs checks the tests notice breakage |
| 8. Effects behind protocols | Same as 1: the core can't perform effects, so they can only live in the shell |

## Two things that are not FP techniques but make the FP pay off

- **The spec and contracts are owned by a human.** Agents may draft changes, but only with the
  owner's approval in the session (`.claude/settings.json` asks), and `.github/CODEOWNERS` requires
  the owner's review on the PR. spec-evidence fails if a spec names evidence that doesn't exist.
- **Every PR declares its relation** to existing behavior: **equivalence**, **same contract**,
  **bug fix** or **new behavior** (see AGENTS.md and the PR template). Without that, an agent
  could "prove" a change correct against a spec it weakened itself.

---

## Not in the template yet

Add these when a project needs them.

- **Effects as data:** the core returns a closed union of effect dataclasses, such as
  `SendPayment` or `ScheduleRetry`, and the shell interprets them. The example only returns events.
- **Injected facts:** time, exchange rates and authorization decisions passed in as arguments
  rather than read by the core. The example doesn't need any yet.
- **Typestate** for protocol order in the shell, with generic classes (`Connection[Unauthenticated]`
  → `Connection[Authenticated]`). Never for aggregate state, which is rebuilt from events at
  runtime and stays a union ([domain-modeling.md](domain-modeling.md#2-choosing-types)).
- **Process managers and sagas** for workflows across aggregates or waiting on the outside world:
  a saga maps events to commands and compensations; a process manager is another decider with its
  own stream, idempotent by causation id, with a timeout event for a step that never completes
  ([domain-modeling.md](domain-modeling.md#6-not-in-the-template-yet-process-managers-and-sagas)).
- **Relational checks between old and new code** for refactors that claim to change nothing: run
  both versions on the same generated inputs and compare (`crosshair diffbehavior` does this
  symbolically).
- **A verified Rust core** via PyO3 for rules that need a proof ([deeper-verification.md](deeper-verification.md)).
- **Snapshots**, only when a stream gets long. Chassaing calls reloading every event "perfectly
  reasonable for short streams" (under about 100 events). A snapshot is state at a version, and
  it goes stale whenever the state's shape changes, so it needs a version and an upcast too.
- **Upcasting** when an event's shape changes: keep stored events immutable and convert old
  versions as they are read. The `eventsourcing` library does this with a `class_version` and
  `upcast_vX_vY` methods, for events and snapshots alike. The version field, the upcaster chain and
  the golden corpus that tests them are in
  [persistence.md](persistence.md#event-versioning-and-upcasters).

## Event-sourcing pitfalls reported from production

The best evidence is a grounded-theory study of 19 event-sourced systems and 25 engineers (Overeem
et al., *Journal of Systems and Software*, 2021). None of the 19 is written in Python; the
lessons are about the pattern, not the language. Its five challenges, and where this template
stands:

| Reported challenge | Here |
|---|---|
| Evolving events (12 engineers use upcasters; loading slows as upcasters stack up, and a store of many schemas is harder to analyse; rewriting events in place breaks immutability) | not needed yet; when it is, follow [persistence.md](persistence.md#event-versioning-and-upcasters) |
| Rebuilding projections is slow (10 engineers) | the read model is a separate fold with its own position, so it can be rebuilt alone; make each projection independent for the same reason |
| Steep learning curve | the `decider-core` skill and this page |
| Lack of mature tooling | the core needs none: the store is a `Protocol` |
| Personal data in an immutable log | out of scope; the study's systems anonymise and rewrite events, or keep personal data in a separate store |

Practitioner reports (opinion, not measurement) add: projections must tolerate the same event
twice, and snapshots must be regenerated when the aggregate's shape changes.

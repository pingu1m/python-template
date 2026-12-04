# Code quality

How code in this template should read, and which tool holds each rule in place. The evidence level
of each rule is marked: most style rules are conventions from PEP 8, PEP 257 and the Google Python
Style Guide, not research results, and the size limits are prompts to look, not evidence.

The empirical case for the gates is narrow but consistent: in 1,210 merged agent bug-fix PRs across
206 Python repositories, 89% of the new static-analysis issues were code smells, 7% security
hotspots, 4% bugs and none vulnerabilities (MSR '26). A larger study of 302,600 AI-written commits
found 22.7% of the issues still present in the latest version. Agents mostly add maintainability
debt, and that debt is exactly what lint, type and duplication tools detect. No study yet shows
that the gates improve agent output; they are a bet on that evidence.

## Naming (PEP 8)

- `snake_case` for functions, methods, variables and modules; `CapWords` for classes and type
  aliases; `UPPER_CASE` for module-level constants. Ruff's `N` rules check the first two; no rule
  can tell which names are meant as constants, so that one is review.
- A name says what a thing **is** or **does** in the domain: `Amount`, `decide`, `InsufficientFunds`.
- No weasel words: `Manager`, `Service`, `Helper`, `Util`, `Handler` as a class name, `Data`,
  `Info`. If you can't name it without one, the responsibility isn't clear yet. The ledger's
  application step is a function called `handle`, not a `LedgerService`. (One organization's
  guideline, Microsoft's; opinion, not evidence.)
- Give distinct things distinct names even when Python's namespaces would allow reuse: the
  command is `OpenAccount`, the status `Open`, the event `AccountOpened`.

## Ruff: the rule groups and why each is on

`ruff.toml` lists every group with `select`, never `extend-select`, so the set in force is the set
you read (Ruff's own advice). Add a group deliberately, one at a time.

| Group | Why |
|---|---|
| `E`, `W`, `F` | pycodestyle and pyflakes: the baseline (unused and undefined names, syntax-level smells) |
| `B` | bugbear: likely bugs (mutable defaults, loop-variable capture, `assert False`) |
| `N` | PEP 8 naming |
| `D` (Google convention) | Docstrings on public modules, classes and functions (`D105`/`D107` off: magic methods and `__init__` are covered by the class) |
| `C90` | McCabe complexity ≤ 10 |
| `PLR`, `PLE`, `PLW` | Pylint's refactor, error and warning rules: ≤ 5 arguments, ≤ 12 branches, ≤ 6 returns, ≤ 50 statements, magic values |
| `BLE` + `E722` | No blind `except Exception` and no bare `except:` (PEP 8, Google; small models are measurably prone to it) |
| `S` | Bandit's security checks (`subprocess` with untrusted input, `assert` for validation, weak hashes). `check-typed-exception` is on, so `S110`/`S112` also fail `except ValueError: pass` / `continue` and `except* ...: pass`, not only broad handlers |
| `UP` | Current syntax for the pinned Python (3.14) |
| `SIM`, `RET`, `C4`, `PIE`, `PERF` | Simpler equivalent forms; agents write the long way round |
| `RUF` | Ruff's own, including `RUF100`: an unused `noqa` fails, so suppressions can't go stale |
| `I` | Import order |
| `T20` | No `print`: write to a stream you were given |
| `PGH` | No blanket `# noqa` or `# type: ignore` |
| `TRY`, `RSE` | Exception style: raise specific types, don't wrap the whole body in `try` |
| `FBT` | No boolean positional arguments: name both cases (an enum or a keyword) |
| `ARG`, `SLF` | Unused arguments; reaching into another object's private members |
| `A`, `ISC`, `PTH`, `TID`, `PT` | No shadowed builtins, no implicit string concatenation, `pathlib` over `os.path`, absolute imports only, pytest style |

Tests may use `assert`, skip docstrings and use literal numbers (`per-file-ignores`). `tools/` may
call subprocesses with fixed arguments.

**Size limits are prompts, not evidence.** No source in the research justified a specific number;
Clippy's maintainers retreated from "cognitive complexity" because it can't be measured well. When
a limit fires, look: usually the function does two jobs (the ledger's `_decide_open` became three
functions for that reason). If it truly doesn't, suppress the one line with a reason.

## Suppressions

```python
value = compute()  # noqa: PLR2004 -- the protocol fixes this port
```

- Name the rule and give a reason after ` -- `; tidy fails otherwise.
- `# type: ignore` does nothing here (`enableTypeIgnoreComments` is off); use
  `# pyright: ignore[ruleName] -- reason`, which fails when it stops being needed.
- File-level switches (`# ruff: noqa`, `# pyright: basic`) are rejected outright.
- Equivalent mutants get `# pragma: no mutate -- why the mutant can't change behavior`.

## Typing

- basedpyright in `recommended` mode: every rule on, any warning fails. With `reportAny` and
  `reportExplicitAny`, no `Any`, written or inferred, gets through; with the pinned version and
  config, "strict" means one thing here (the word means different things in mypy, Pyright and
  Pyrefly).
- Strict everywhere, tests and tools included. A legacy codebase would ratchet towards this
  (Dify's real numbers were 46% coverage; see the ratchet below); a template starts at 100%.
- Model data with `@final` frozen, slotted dataclasses joined in unions; `NewType` for ids; a class
  with checked operations for quantities; `ClassVar` for per-class constants; `Final` for module
  constants. Use `match` with one `case` per variant; the checker fails a missing one. Why each,
  and how the checkers compare: [functional-patterns.md](functional-patterns.md) §3 and §4.
- The core uses the standard library's dataclasses, not attrs, msgspec or Pydantic: they need no
  dependency, every checker understands them, and `__post_init__` checks re-run on
  `dataclasses.replace`. msgspec's `Struct(...)` doesn't validate on construction (only on decode),
  so it can't guard an invariant. attrs earns its place only when many classes need declarative
  validators. (Opinion, from probes of attrs 26.1 and msgspec 0.23; no independent benchmark
  survived the research.)
- At the edge, parse into these types instead of passing dicts or Pydantic models inward: parse,
  don't validate. The boundary model is `ConfigDict(strict=True, extra="forbid", frozen=True)`
  with a `Literal`-tagged discriminated union and ranges in the type (`src/ledger/cli.py`).
- Why strict: lax Pydantic turns `"5"`, `5.0` and `True` into the int `5`/`5`/`1`, and `"yes"`,
  `"off"` and `1` into booleans (Pydantic's conversion table). Strict mode is not total either:
  **in JSON mode** it still accepts strings for `datetime`, `date`, `UUID` and `Decimal`, and arrays
  for `tuple` and `frozenset`, so constrain those further (time zone, quantum).
  `model_construct` skips validation entirely; never call it on untrusted data.

### Why basedpyright, and not another checker

Checked in December 2026; the evidence on bug-finding is thin, so the choice rests on what each
checker can be configured to fail.

| Checker | Bans written `Any` | Bans inferred `Any` | Match exhaustiveness | Why not the gate |
|---|---|---|---|---|
| basedpyright `recommended` | `reportExplicitAny` | `reportAny` + `reportUnknown*` | `reportMatchNotExhaustive` | (the gate) |
| Pyright strict | No | `reportUnknown*` only | Yes, in strict | No `Any` ban |
| mypy `--strict` | Extra flag (`disallow_any_explicit`) | Extra flag (`disallow_any_expr`) | Extra code (`exhaustive-match`) | Every strict part is an opt-in outside `--strict` |
| Pyrefly strict | Extra code (`explicit-any`, off by default) | `implicit-any` | Not checked; `assert_never` works | Closest alternative; no independent evidence it finds more |
| ty 1.0 | No | No general rule | Not checked; `assert_never` works | Never reports missing annotations; types them as `Unknown` |

- `all` instead of `recommended` would add one rule, `reportIncompatibleUnannotatedOverride`, which
  can't fire when everything is annotated.
- Pyright, which basedpyright forks, led the typing-spec conformance suite in the latest checked
  run (136 of 139, March 2026). No current run covers ty 1.0 or basedpyright itself.
- ty and Pyrefly answer editor requests about 10 to 20 times faster than Pyright (Microsoft's
  python-lsp-compare, December 2026). That is editor latency, not gate time or bug-finding.
- ty now models Pydantic v2 `strict`, `frozen` and `extra="forbid"`; aliases, `model_validate` and
  validator input types are still incomplete.
- No shadow checker. Both claims that running a second checker pays off were refuted on checking,
  and nobody has measured what one adds on top of basedpyright. Revisit when someone does.

### Ratcheting a legacy codebase

The template starts at zero diagnostics and needs no ratchet. To adopt the config on legacy code:

1. Make the checker pass on a bounded subset first (mypy's docs say 5,000 to 50,000 lines).
2. Turn strictness on per module as modules are finished: Pyright's `strict` path list or
   `executionEnvironments`, mypy's per-module overrides; or start strict and subtract rules.
3. Freeze the rest with `basedpyright --writebaseline`, which records today's errors so only new
   ones fail. (The flag exists in the pinned 1.40.2; no study has shown how well baselines hold
   up across upgrades.)

### Immutability is shallow and static

- `frozen=True` raises on attribute assignment, but `object.__setattr__` bypasses it and a `list`
  inside a frozen object stays mutable. Fields of core types hold `tuple`, `frozenset` or other
  frozen values; on 3.14, a map-like field is a tuple of pairs or `types.MappingProxyType`.
- basedpyright, mypy and ty all reject assignment to a frozen field, reassigning a `Final` name,
  writing a `ReadOnly` TypedDict key, item assignment on a `tuple` and `frozenset.add`. None of
  them flags `object.__setattr__` or mutating a list held by a frozen object (probed 2026-12-02).
- `ReadOnly` (PEP 705) applies to TypedDict keys only and is static-only; use it for boundary
  shapes, not core invariants. `ReadOnly` attributes on classes (PEP 767) are a draft, and
  `frozendict` (PEP 814) arrives in 3.15; neither exists on 3.14.

## Errors

Exceptions are Python's native error channel, and the language keeps investing in them
(`ExceptionGroup`, `except*` and `add_note` in 3.11); it has no `Result` type. This template still
returns values for business outcomes, because a union is the one error shape the type checker can
make the caller handle. The tool behavior below was probed against this repo's config (Ruff
0.17.6, basedpyright `recommended`, December 2026); sources in [sources.md](sources.md).

- Business outcomes are values: return a union of frozen dataclasses, each with a stable `code`,
  and let the type checker force the caller to handle it. The ledger never raises for a rejected
  command. basedpyright fails a caller that reads a field without narrowing first.
- Handle an outcome with `match`, one `case` per variant. Never `case _:` (or a defaulting `else`)
  on an outcome or error union: basedpyright's `reportMatchNotExhaustive` then passes silently when
  a new error code is added. Review checks this; no tool does.
- Never return `None` for a failure. `T | None` makes the caller check, but loses the reason; `None`
  means "absent", never "failed". No lint rule sees `except X: return None`.
- No custom non-union `Outcome` class and no `returns` library. A class that isn't a union or enum
  gets no exhaustiveness checking. `returns` needs a mypy-only plugin for most of its typing
  (basedpyright gets plain generics), adds a second dialect (`bind`, `flow`), and its `@safe`
  catches every `Exception` by default: a broad `except` no linter sees.
- Raise only for programming errors (an invariant your own code broke) and let them crash.
- Catch only specific exceptions, at the boundary that expects them, with the `try` as small as
  possible: `src/ledger/cli.py` catches `ValidationError` around one call. Never `except:` or
  `except Exception:` (Ruff fails both).
- Ruff's gaps are by design: `BLE001` exempts a broad handler that re-raises (`raise`, `raise X from
  err`) and one that logs with `exc_info` (`logger.exception`) even if it then swallows the error.
  So: log once, at the boundary that decides the outcome; everywhere else let it propagate. A
  handler never only logs and carries on.
- Translating an error: `raise DomainSpecific(...) from err`. Only adding context and keeping the
  type: `err.add_note(...)`, then `raise` (PEP 678). Data a caller must read is a typed attribute,
  never text in the message or a note.
- `except*` re-raises what it doesn't match, but `except* X: pass` still swallows `X`; `S110` fails
  it here. Use groups only in the shell (`asyncio.TaskGroup`); the core has no concurrency.
- Never `assert` to validate input; asserts vanish under `python -O` (Ruff `S101` outside tests).

## Docstrings

- Docstrings are **interface contracts** on public items only: one summary line saying what it
  does, then what it returns and what it rejects or raises, when that isn't obvious from the
  signature. PEP 257; Ruff `D` checks presence and format, not truth.
- Private helpers (`_name`) usually need none; a good name and types say enough.
- Module-level constants get a docstring line below them saying what the value is and why it has
  that value (tidy checks this).

## Comments

**No comment by default.** A comment is only for a local, non-obvious reason the code can't
express, such as "the store is append-only, so a retry can't reorder events". Every other kind of
"why" has a checked home:

| The why | Lives in |
|---|---|
| What the system must do | `specs/` (owner-approved) and `contracts/` |
| Why the architecture is this shape | `docs/adr/` |
| Why this change was made | The commit message and PR description |
| What a thing is | Its name and its type |
| What a function promises | Its docstring and its tests |

Why so strict: GPT-4 wrote an inaccurate statement in about one in five generated comments (Kang
et al.), and PEP 8 already says a comment that contradicts the code is worse than none. Rejected
mechanically by tidy:

- **commented-out code**: agents copy defective commented-out code into new code (Comment Traps,
  FSE 2026). Delete it; git remembers.
- **change-history comments** ("added", "previously", "now uses"): describe the end state.
- **to-dos without an issue**: `TODO(#123)`.

## Smells and the tool that catches each

| Smell | Caught by | Gap |
|---|---|---|
| Long function, many branches, deep logic | `C901`, `PLR0912`/`0915`/`0911` | Thresholds are conventions |
| Long parameter list, flag arguments | `PLR0913`, `FBT` | |
| Large file | tidy (800 lines) | |
| Primitive obsession | Review; the decider skill's value types | No tool |
| Magic numbers | `PLR2004` | |
| Dead code | `F401`/`F841`, mutation testing (`no tests` mutants), the coverage of contracts | No vulture in the gate yet |
| Duplicated code | Review; mutation testing exposes copies that tests don't cover | Ruff doesn't detect it; add pylint `duplicate-code` or jscpd non-blocking if it grows |
| Swallowed errors | `BLE001`, `E722`, `S110`/`S112` (typed handlers too), `TRY400`, `TRY203` | Log-and-swallow with `logger.exception`, `return None` from a handler, `case _:` on an outcome union: review |
| Untyped code, `Any` | basedpyright `recommended`, `reportAny`, `reportExplicitAny` | |
| Mutable shared state | Frozen dataclasses; `B006`/`B008`/`RUF012` | Freezing is shallow; `object.__setattr__` is not flagged |
| Coerced boundary input | Pydantic strict mode, `extra="forbid"` | Strict JSON still parses strings into `datetime`, `UUID`, `Decimal` |
| Feature envy across layers | Import Linter | Within a layer: review |
| Stale or wrong comments | tidy (history, commented-out code), the comment rule | Truth of prose: review |

## Agent smells

What agents do that humans less often do, and the check for each:

- **Duplication instead of reuse.** Agents re-implement a helper that exists two files away.
  Search before writing; reviewers watch for it; mutation testing flags the untested copy.
- **Tautological tests.** A test that recomputes the expected value with the same logic as the code
  can't fail. Expected values come from the spec (the contract scenarios, the transcribed table in
  `tests/laws.py`), from a simpler independent computation, or from hand-worked examples. Mutation
  testing finds tests that can't fail; `tidy` rejects assertions that are always true. See
  [test-quality.md](test-quality.md).
- **Over-mocking.** Agents add mocks more often than people, and their mocks run without being
  faithful. Core tests may not mock (`tidy`); the shell uses real fakes such as the in-memory store.
- **Over-abstraction.** Interfaces with one implementation, factories for one product, layers that
  forward calls. Add a `Protocol` when a second implementation exists or a test needs one (the
  store has both).
- **Docs that narrate the design journey.** "We first tried X, then switched to Y" belongs in an
  ADR or the commit. Docs and comments describe the end state.
- **Weasel-word names.** `LedgerManager`, `AccountService`, `DataHelper`: see Naming.
- **Broad `except` to make a failure go away.** Banned by lint; a failure is information. The
  lint-clean variants (`logger.exception` then carry on, `return None`, `case _:`) are review's
  job. No verified study measures how often agents do this; the rule rests on the cost of a
  hidden failure, not on an agent rate.
- **Weakening the check instead of fixing the code.** Suppressions need reasons, gate config is
  denied to agents, and specs and contracts are owner-approved.

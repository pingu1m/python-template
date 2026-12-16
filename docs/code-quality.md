# Code quality

How code in this template should read, and which tool holds each rule in place. Each rule is
tagged with its evidence: **official** (PEP 8, PEP 257, the typing docs, a tool's own
documentation), **guideline** (one organization's documented opinion, such as the Google Python
Style Guide or Microsoft's Pragmatic Rust Guidelines), or **study** (measured data). A rule with
none of these is flagged **opinion**. Most rules here are official or guideline, not measurement;
the size limits are conventions with no study behind any particular number.

The empirical case for the gates is narrow but consistent: in 1,210 merged agent bug-fix PRs across
206 Python repositories, 89% of the new static-analysis issues were code smells, 7% security
hotspots, 4% bugs and none vulnerabilities (MSR '26). A larger study of 302,600 AI-written commits
found 22.7% of the issues still present in the latest version. Agents mostly add maintainability
debt, and that debt is exactly what lint, type and duplication tools detect. The evidence that
gates help is narrower still: feeding a tool's findings back into the agent's loop cuts what that
tool flags (see [Evidence](#evidence-do-gates-and-rules-help)); whether smell-specific gates
improve real agent PRs is unmeasured.

## Naming (official: PEP 8)

- `snake_case` for functions, methods, variables and modules; `CapWords` for classes and type
  aliases; `UPPER_CASE` for module-level constants. Ruff's `N` rules check the first two; no rule
  can tell which names are meant as constants, so that one is review.
- A name says what a thing **is** or **does** in the domain: `Amount`, `decide`, `InsufficientFunds`.
- No weasel words: `Manager`, `Service`, `Helper`, `Util`, `Handler` as a class name, `Data`,
  `Info`. If you can't name it without one, the responsibility isn't clear yet. The example's
  application step is a function called `handle`, not a `LedgerService`. (Guideline:
  Microsoft's M-WEASEL-WORDS.)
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
| `PLR`, `PLE`, `PLW` | Pylint's refactor, error and warning rules: ≤ 5 arguments, ≤ 5 positional (`PLR0917`), ≤ 12 branches, ≤ 6 returns, ≤ 50 statements, magic values. Only stable rules: the preview ones (`PLR0904` public methods, `PLR0914` locals, `PLR1702` nesting, `PLR6301` no-self-use) stay off until Ruff stabilizes them |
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

Size limits are prompts to look, not targets: see [Size limits](#size-limits-prompts-to-look-not-targets).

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
- Model data with `@final` frozen, slotted dataclasses joined in unions; a validating class for
  ids, and one with checked operations for quantities; `ClassVar` for per-class constants; `Final`
  for module constants. Use `match` with one `case` per variant; the checker fails a missing one. Why each,
  and how the checkers compare: [functional-patterns.md](functional-patterns.md) §3 and §4.
- The core uses the standard library's dataclasses, not attrs, msgspec or Pydantic: they need no
  dependency, every checker understands them, and `__post_init__` checks re-run on
  `dataclasses.replace`. msgspec's `Struct(...)` doesn't validate on construction (only on decode),
  so it can't guard an invariant. attrs earns its place only when many classes need declarative
  validators. (Opinion, from probes of attrs 26.1 and msgspec 0.23; no independent benchmark
  survived the research.)
- Only mypy flags `dataclasses.replace(x, wrong_field=...)`; basedpyright 1.40 and ty 1.0 don't,
  so a misspelled field in `replace` fails only when the line runs. Every `replace` call needs a
  test that reaches it (probed 2026-12).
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
  shapes, not core invariants (official: PEP 705). `ReadOnly` attributes on classes (PEP 767) are a draft, and
  `frozendict` (PEP 814) arrives in 3.15; neither exists on 3.14.

## Errors

Exceptions are Python's native error channel, and the language keeps investing in them
(`ExceptionGroup`, `except*` and `add_note` in 3.11); it has no `Result` type. This template still
returns values for business outcomes, because a union is the one error shape the type checker can
make the caller handle. The tool behavior below was probed against this repo's config (Ruff
0.17.6, basedpyright `recommended`, December 2026); sources in [sources.md](sources.md).

- Business outcomes are values: return a union of frozen dataclasses, each with a stable `code`,
  and let the type checker force the caller to handle it. The example never raises for a rejected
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
- Ruff's `SIM105` offers `contextlib.suppress(X)` in place of `try: ... except X: pass`. That fix
  still swallows the error, and once applied no rule flags it (`S110` sees only the `try` form).
  Never apply it to silence `S110`: handle the error or let it propagate.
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

## Size limits: prompts to look, not targets

The limits are `C901` (complexity 10), `PLR0913`/`PLR0917` (5 arguments, 5 positional),
`PLR0912` (12 branches), `PLR0911` (6 returns), `PLR0915` (50 statements) and tidy's 800 lines per
file. They are conventions; no study stands behind any of these numbers:

- McCabe's 10 came from experience "in a particular context", in the words of the benchmark study
  below. Pylint's 5 arguments, 12 branches, 6 returns and 50 statements, SonarQube's cognitive
  complexity 15 and this template's 800 lines are defaults. (Official: the tools' documented
  defaults, not measured thresholds.)
- The best-known derived thresholds (Alves et al., ICSM 2010: complexity 6/8/14, method size
  30/44/74 lines, 2/3/4 parameters) are percentiles of 100 Java and C# systems, never checked
  against defects. (Study, but not of defects or of Python.)
- On Python fragments labelled by 37 developers, a "Long Method ≥ 67 lines" rule had precision 1.00
  and recall 0.05: a fixed line count misses most of what people call too long. (Study: SBES 2026
  preprint.)
- Complexity is not just size: across 17.6M Java methods and 6.3M C functions the R² between
  cyclomatic complexity and lines is only 0.40-0.44. So capping both length (`PLR0915`) and
  complexity (`C901`) is defensible, even though neither value is. (Study: JSEP 2015.)
- Clean Code says functions should be very small; A Philosophy of Software Design says modules
  should be deep (a narrow interface over real work) and warns against splitting what must be
  read together. Both are opinion: Martin writes that he cannot cite research showing very small
  functions are better, and a 2022 review found no controlled experiments on function size
  (Braver and Feitelson). Observational data is Java or Cobol and mixed: class size correlates
  only weakly with defects, and no study finds a size threshold. Deep modules have no empirical
  test that we found.
- The controlled studies that exist support a narrower rule than either book. Extracting a method
  helped on hard tasks and hurt on simple ones (study: Java novices, eye tracking, 2026).
  Extracting intermediate variables helped Python-experienced readers only when the names were
  meaningful; `tmp1` gave no benefit (study: Cates, Yunik, Feitelson). Humans split long Python
  functions at `if` and `try` blocks, not along data flow, so "extracted" does not mean "well cut"
  (study).

Clippy's maintainers retreated from "cognitive complexity" because it can't be measured well. When
a limit fires, look: usually the function does two jobs (the example's `_decide_open`,
`_decide_deposit` and `_decide_withdraw` are three functions, not one, for that reason). If it truly doesn't, suppress the one line with a reason. Then:

- Extract when the piece has a name that says what it does and one cohesive job. If the name would
  be `part_two` or `helper`, leave the code inline.
- Prefer a function with a narrow signature and real work inside over a chain of one-line
  forwarders. A helper called from one place that only renames its caller's variables is shallow.
- Choose a function over a class unless there is state that must stay consistent across calls.
  (Opinion; no evidence either way for Python.)
- Do not split a file to get under a line limit; split when two parts have different reasons to
  change.

**A `match` that grows one arm per event type** (`evolve`, `upcast`) passes `PLR0911` (6 returns)
until about the fifth event type. That function does one job, read as one table, so don't split it
into a dispatcher and helpers: the split breeds equivalent "remove the fall-through arm" mutants
(seen in a test drive). Either suppress the one rule with its reason, on the `def` line, which
fits within 100 columns when the parameters wrap:

```python
def evolve_status(  # noqa: PLR0911 -- one arm per event type, read as one table
    status: Status, event: BookingEvent
) -> Status:
    """The status after `event`."""
```

or, when every arm only builds a value, use a dict from event type to function. The limit itself
stays as it is.

## Refactoring safely

Refactoring means behavior does not change, and that has to be shown, not assumed. The PR says
**equivalence** (see AGENTS.md).

**Tools help but do not prove.**

- Rope (rename, inline, move) failed on real code: a 2025 preprint found hundreds of failures
  across its refactorings on one project, caught only by a type-check comparison that cannot see
  behavior changes (study: unreviewed preprint, Rope 1.3.0).
- LibCST codemods are tested by before-and-after code strings; the docs promise no behavior
  guarantee.
- Ruff fixes are marked safe or unsafe (official: Ruff's docs; not checked in this research). Review
  every fix applied with `--unsafe-fixes`.
- Python can break the assumptions behind a catalog step: `getattr` by name, monkeypatching,
  decorators, dynamic dispatch, re-exports. A green type check after a tool edit means no new
  type errors, nothing more.

**Evidence that behavior held, in order of strength:**

1. A spec property or law that already covers the code (this template's default evidence).
2. A characterization test written before the change that pins current behavior, even where it is
   wrong; commit it first, separately.
3. An old-vs-new Hypothesis property: keep the old function as a reference oracle for the life of
   the PR, assert equal results on generated inputs, delete the oracle before merge. Oracle-style
   properties are the most common real-world Hypothesis pattern (30% of 367 sampled tests), but
   Ghostwriter fully automated only 18% of the eligible ones; write these by hand.
4. Mutation testing on the touched code: it shows whether tests 1 to 3 can fail at all. (Opinion:
   common practice, not measured in this research.)

**Agents and refactoring.** In a 2026 benchmark, agents followed a specified refactoring well but
often missed the refactorings humans chose when told only an area to improve. Splitting the work
into propose, review, then implement improved alignment (study: CodeTaste; abstract only, not
Python-specific). Give an agent the refactoring to perform, ask for a proposal first when you
cannot, and keep one refactoring per commit.

## Smells and the tool that catches each

| Smell | Caught by | Gap |
|---|---|---|
| Long function, many branches, deep logic | `C901`, `PLR0912`/`0915`/`0911` | Thresholds are conventions |
| Long parameter list, flag arguments | `PLR0913`, `PLR0917`, `FBT` | |
| Data clumps | Review; `PLR0913` hints (its fix is often grouping into a dataclass) | No tool |
| Large file | tidy (800 lines) | |
| Primitive obsession | Review; the decider skill's value types | No tool |
| Magic numbers | `PLR2004` | |
| Dead code | `F401`/`F841`/`ARG`, mutation testing (`no tests` mutants), the coverage of contracts | File-local only; whole-program unused functions and classes: review, or a manual vulture sweep (below) |
| Duplicated code | Review; mutation testing exposes copies that tests don't cover | No clone detector is in the gate. Ruff doesn't detect it; token clone tools (pylint `duplicate-code`, jscpd) are argued, not shown, to miss the same-logic-different-words copies agents write; add one non-blocking if copies grow |
| Swallowed errors | `BLE001`, `E722`, `S110`/`S112` (typed handlers too), `TRY400`, `TRY203` | Log-and-swallow with `logger.exception`, `return None` from a handler, `case _:` on an outcome union: review |
| Untyped code, `Any` | basedpyright `recommended`, `reportAny`, `reportExplicitAny` | |
| Mutable shared state | Frozen dataclasses; `B006`/`B008`/`RUF012` | Freezing is shallow; `object.__setattr__` is not flagged |
| Coerced boundary input | Pydantic strict mode, `extra="forbid"` | Strict JSON still parses strings into `datetime`, `UUID`, `Decimal` |
| Feature envy across layers | Import Linter | Within a layer: review |
| Stale or wrong comments | tidy (history, commented-out code), the comment rule | Truth of prose: review |

**The design smells have no tool.** Feature envy within a layer, data clumps, primitive obsession,
shotgun surgery, divergent change, speculative generality, message chains and middle man have no
Ruff or Pylint rule. PyExamine (MSR 2025) is the one Python detector that targets design smells,
but its evaluation is 94 preselected snippets judged by each project's developer, it reports
recall only, and the claim that it covers these particular smells did not survive verification.
Review is the check; the decider pattern and value types prevent the commonest ones.

**Tools considered and left out of the gate** (measured 2026-12-02 on this repo and on an
85,000-line open-source Python project; small samples, not false-positive rates):

| Tool | Cost | What it found | Why it's not in the gate |
|---|---|---|---|
| vulture at 60% (its default) | < 1 s | Here, framework-called names only (Pydantic `model_config`, Hypothesis rules) | Too noisy to block. Fine as an occasional `uvx vulture src tests` sweep |
| vulture at 90% or 100% | < 1 s | 0 here; elsewhere 7, mostly protocol-required arguments | Covers what `F401`, `F841` and `ARG` already see |
| Pylint `duplicate-code` (`R0801`) | 2.8 s here, 10 s at 85k lines | 0 here; real copies elsewhere | Needs a new dependency (owner decision) and has no measured precision. Compares only pairs of different files. The first candidate if copies appear: `uvx pylint --disable=all --enable=duplicate-code src tests tools` |
| jscpd | 24 s at 85k lines | 37 clones elsewhere | Slowest, and needs Node |
| `ERA001` | 0 | | tidy already rejects commented-out code; Ruff warns that `ERA001` flags code-like prose |

## Agent smells

What agents do that humans less often do, and the check for each. Measured in 2025–2026 studies
of agent PRs and frontier agents (each a single preprint; details in the evidence table below):
new lint findings in about a quarter to a third of PRs, mostly convention-level; reimplementing
existing logic; and code that grows more verbose and more complex with every iteration. The rest of
this list is practitioner experience, not measurement: no study has yet counted broad excepts,
`Any`, dead code, stale comments, dependency sprawl or tautological tests in agent Python.

- **Duplication instead of reuse.** Agents re-implement a helper that exists two files away: on
  one Python repository (crewAI), new agent functions were about 1.87× more similar to existing
  ones than new human functions, measured by embedding similarity (study). The copies are mostly
  the same logic in different words, which token-based clone detectors (pylint `duplicate-code`,
  jscpd) are argued, not shown, to miss, and duplicate-code was not
  a top agent lint finding. Search before writing; reviewers watch for it; mutation testing flags
  the untested copy.
- **Erosion over iterations.** Each extension adds a little verbosity and concentrates complexity
  in a few large functions; all 15 frontier agents in SlopCodeBench did this, 5–7× faster than
  human repositories. A one-time snapshot passes while the trend worsens, which is why the size
  and complexity limits apply to every change, not only new files.
- **Deleting the feature to pass the check.** Told to fix a finding, agents sometimes remove the
  code that triggered it. A green gate after a fix is not proof the behavior survived: review the
  diff for removed behavior; mutation testing, the contracts and the spec-evidence check catch
  some of it.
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
- **Unrelated refactoring and new dependencies.** Both are banned in AGENTS.md as plain "don't"
  rules, the one kind of rule-file line with (fragile) evidence of helping.

## Evidence: do gates and rules help?

| Lever | What was measured | Result | Strength |
|---|---|---|---|
| Lint and security feedback in the loop ([2508.14419](https://arxiv.org/abs/2508.14419)) | GPT-4o, Pylint and Bandit findings fed back up to 10 rounds | Flagged samples: readability > 80% → 11%, reliability (incl. broad-except) 55% → 11%, security > 40% → 13%; correctness up about 10 points | Not agentic, one model; the same tool guides and scores |
| Located findings for Claude Code ([2611.29162](https://arxiv.org/pdf/2611.29162)) | 31 planted rule violations in 25 PRs, three Claude models | Repair rate roughly doubled (e.g. 46% → 90%); without a deletion check, agents removed the feature in far more runs | Vendor's own checker; planted defects, few Python PRs |
| Context files, AGENTS.md ([2602.11988](https://arxiv.org/abs/2602.11988)) | SWE-bench-style resolution | Agents follow them (tools named, more tests run) but resolution moved −2% to +2.4%, not significant; cost +19–23% | Pass rate only, not quality |
| Rule sets for Claude Code ([2604.11088](https://arxiv.org/html/2604.11088)) | 58 SWE-bench Verified tasks, Opus 4.6 | Every rule set beat no rules by 6.9–13.8 points, but no rule set beat another significantly (p = 0.697), so the study can't rank curated against random rules; removing "don't refactor unrelated code" cost about 20 points (p = .016) | Small sample; baseline itself varied by 10 points |
| Anti-slop prompt ([SlopCodeBench](https://arxiv.org/html/2603.24755)) | Verbosity and erosion over iterations | Starting verbosity −28–36%, erosion −34–58%; the degradation rate unchanged; cost +12% | Benchmark, authors' own metrics |

What follows for this template:

- **The hooks are the part with evidence.** `after-edit.sh` feeds Ruff's findings back after every
  edit and `before-stop.sh` feeds basedpyright, Import Linter, tidy, spec-evidence and pytest
  before the agent can stop, whatever changed (specs and docs included): the
  feedback-in-the-loop shape that measurably cut lint findings. The full gate still runs in CI.
- **AGENTS.md shapes process, not quality.** Keep it short, written by a human, and heavy on plain
  "don't" rules; the gates, not the prose, are what hold quality.
- **No gate here is evidenced against a specific smell** beyond what its own tool flags. Vulture,
  deptry, mutation testing and clone detection have no agent-specific studies; the checks most
  likely to catch what lint misses (semantic duplicate search, complexity concentration tracked
  over time, a deleted-behavior check) are untested as gates. None is added until it is.

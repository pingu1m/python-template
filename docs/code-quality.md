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
| `PLR`, `PLE`, `PLW` | Pylint's refactor, error and warning rules: ≤ 5 arguments, ≤ 5 positional (`PLR0917`), ≤ 12 branches, ≤ 6 returns, ≤ 50 statements, magic values. Only stable rules: the preview ones (`PLR0904` public methods, `PLR0914` locals, `PLR1702` nesting, `PLR6301` no-self-use) stay off until Ruff stabilizes them |
| `BLE` + `E722` | No blind `except Exception` and no bare `except:` (PEP 8, Google; small models are measurably prone to it) |
| `S` | Bandit's security checks (`subprocess` with untrusted input, `assert` for validation, weak hashes) |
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

**Size limits are prompts, not evidence.** No threshold here has defect data behind it:

- McCabe's 10 came from experience "in a particular context", in the words of the benchmark study
  below. Pylint's 5 arguments, 12 branches, 6 returns and 50 statements, SonarQube's cognitive
  complexity 15 and this template's 800 lines are defaults. (Convention.)
- The best-known derived thresholds (Alves et al., ICSM 2010: complexity 6/8/14, method size
  30/44/74 lines, 2/3/4 parameters) are percentiles of 100 Java and C# systems, never checked
  against defects. (Study, but not of defects or of Python.)
- On Python fragments labelled by 37 developers, a "Long Method ≥ 67 lines" rule had precision 1.00
  and recall 0.05: a fixed line count misses most of what people call too long. (Preprint, SBES 2026.)
- Complexity is not just size: across 17.6M Java methods and 6.3M C functions the R² between
  cyclomatic complexity and lines is only 0.40-0.44. So capping both length (`PLR0915`) and
  complexity (`C901`) is defensible, even though neither value is. (Study, JSEP 2015.)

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
  (Dify's real numbers were 46% coverage); a template starts at 100%.
- Model data with frozen dataclasses and unions; `NewType` for ids; `ClassVar` for per-class
  constants; `Final` for module constants. Use `match` with one `case` per variant; the checker
  fails a missing one.
- At the edge, parse into these types (Pydantic, strict mode, `extra="forbid"`) instead of passing
  dicts inward: parse, don't validate.
- ty (Astral) and Pyrefly are worth shadow-running before switching; speed is not defect-catching.

## Errors

- Business outcomes are values: return a union and let the type checker force the caller to
  handle it. The ledger never raises for a rejected command.
- Raise only for programming errors (an invariant your own code broke) and let them crash.
- Catch only specific exceptions, at the boundary that expects them, with the `try` as small as
  possible: `src/ledger/cli.py` catches `ValidationError` around one call. Never `except:` or
  `except Exception:` (Ruff fails both).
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
| Long parameter list, flag arguments | `PLR0913`, `PLR0917`, `FBT` | |
| Data clumps | Review; `PLR0913` hints (its fix is often grouping into a dataclass) | No tool |
| Large file | tidy (800 lines) | |
| Primitive obsession | Review; the decider skill's value types | No tool |
| Magic numbers | `PLR2004` | |
| Dead code | `F401`/`F841`/`ARG`, mutation testing (`no tests` mutants), the coverage of contracts | File-local only; whole-program unused functions and classes: review, or a manual vulture sweep (below) |
| Duplicated code | Review; mutation testing exposes copies that tests don't cover | Ruff doesn't detect it; add pylint `duplicate-code` or jscpd non-blocking if it grows |
| Swallowed errors | `BLE001`, `E722`, `S110` | |
| Untyped code, `Any` | basedpyright `recommended`, `reportAny`, `reportExplicitAny` | |
| Mutable shared state | Frozen dataclasses; `B006`/`B008`/`RUF012` | Freezing is shallow |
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
| vulture at 60% (its default) | < 1 s | 6 here, 1 real (an unused test strategy); the rest framework-called (Pydantic `model_config`, Hypothesis rules) | Too noisy to block. Fine as an occasional `uvx vulture src tests` sweep |
| vulture at 90% or 100% | < 1 s | 0 here; elsewhere 7, mostly protocol-required arguments | Covers what `F401`, `F841` and `ARG` already see |
| Pylint `duplicate-code` (`R0801`) | 2.8 s here, 10 s at 85k lines | 0 here; real copies elsewhere | Needs a new dependency (owner decision) and has no measured precision. Compares only pairs of different files. The first candidate if copies appear: `uvx pylint --disable=all --enable=duplicate-code src tests tools` |
| jscpd | 24 s at 85k lines | 37 clones elsewhere | Slowest, and needs Node |
| `ERA001` | 0 | | tidy already rejects commented-out code; Ruff warns that `ERA001` flags code-like prose |

## Agent smells

What agents do that humans less often do, and the check for each:

- **Duplication instead of reuse.** Agents re-implement a helper that exists two files away.
  Search before writing; reviewers watch for it; mutation testing flags the untested copy.
- **Tautological tests.** A test that recomputes the expected value with the same logic as the code
  can't fail. Expected values come from the spec (the contract scenarios, the transcribed table in
  `tests/laws.py`), from a simpler independent computation, or from hand-worked examples. Mutation
  testing finds tests that can't fail.
- **Over-abstraction.** Interfaces with one implementation, factories for one product, layers that
  forward calls. Add a `Protocol` when a second implementation exists or a test needs one (the
  store has both).
- **Docs that narrate the design journey.** "We first tried X, then switched to Y" belongs in an
  ADR or the commit. Docs and comments describe the end state.
- **Weasel-word names.** `LedgerManager`, `AccountService`, `DataHelper`: see Naming.
- **Broad `except` to make a failure go away.** Banned by lint; a failure is information.
- **Weakening the check instead of fixing the code.** Suppressions need reasons, gate config is
  denied to agents, and specs and contracts are owner-approved.

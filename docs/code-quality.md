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

## Deep vs shallow: function and module size

Clean Code says functions should be very small; A Philosophy of Software Design says modules
should be deep (a narrow interface over real work) and warns against splitting what must be read
together. Both are **opinion**. Martin writes that he cannot cite research showing very small
functions are better, and a 2022 review found no controlled experiments on function size
(Braver and Feitelson). Observational data is Java or Cobol and mixed: class size correlates only
weakly with defects, and no study finds a size threshold. Deep modules have no empirical test
that we found.

The controlled studies that exist support a narrower rule than either book:

- Extracting a method helped on hard tasks and hurt on simple ones (Java novices, eye tracking,
  2026).
- Extracting intermediate variables helped Python-experienced readers only when the names were
  meaningful; `tmp1` gave no benefit (Cates, Yunik, Feitelson).
- Humans split long Python functions at `if` and `try` blocks, not along data flow, so "extracted"
  does not mean "well cut".

So in this template the size limits (`C901`, `PLR09xx`, 800-line files) are prompts to look, not
targets:

- Extract when the piece has a name that says what it does and one cohesive job. If the name would
  be `part_two` or `helper`, leave the code inline.
- Prefer a function with a narrow signature and real work inside over a chain of one-line
  forwarders. A helper called from one place that only renames its caller's variables is shallow.
- Choose a function over a class unless there is state that must stay consistent across calls.
  (Convention and opinion; no evidence either way for Python.)
- Do not split a file to get under a line limit; split when two parts have different reasons to
  change.

## Refactoring safely

Refactoring means behavior does not change, and that has to be shown, not assumed. The PR says
**equivalence** (see AGENTS.md).

**Tools help but do not prove.**

- Rope (rename, inline, move) failed on real code: a 2025 preprint found hundreds of failures
  across its refactorings on one project, caught only by a type-check comparison that cannot see
  behavior changes (unreviewed preprint, Rope 1.3.0).
- LibCST codemods are tested by before-and-after code strings; the docs promise no behavior
  guarantee.
- Ruff fixes are marked safe or unsafe (tool documentation; not checked in this research). Review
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
4. Mutation testing on the touched code: it shows whether tests 1 to 3 can fail at all. (Common
   practice; not measured in this research.)

**Agents and refactoring.** In a 2026 benchmark, agents followed a specified refactoring well but
often missed the refactorings humans chose when told only an area to improve. Splitting the work
into propose, review, then implement improved alignment (CodeTaste; abstract only, not
Python-specific). Give an agent the refactoring to perform, ask for a proposal first when you
cannot, and keep one refactoring per commit.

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
| Swallowed errors | `BLE001`, `E722`, `S110` | |
| Untyped code, `Any` | basedpyright `recommended`, `reportAny`, `reportExplicitAny` | |
| Mutable shared state | Frozen dataclasses; `B006`/`B008`/`RUF012` | Freezing is shallow |
| Feature envy across layers | Import Linter | Within a layer: review |
| Stale or wrong comments | tidy (history, commented-out code), the comment rule | Truth of prose: review |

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

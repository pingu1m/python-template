# Code quality

How code in this template should read, and which tool holds each rule in place. The evidence level
of each rule is marked: most style rules are conventions from PEP 8, PEP 257 and the Google Python
Style Guide, not research results, and the size limits are prompts to look, not evidence.

The empirical case for the gates is narrow but consistent: in 1,210 merged agent bug-fix PRs across
206 Python repositories, 89% of the new static-analysis issues were code smells, 7% security
hotspots, 4% bugs and none vulnerabilities (MSR '26). A larger study of 302,600 AI-written commits
found 22.7% of the issues still present in the latest version. Agents mostly add maintainability
debt, and that debt is exactly what lint, type and duplication tools detect. The evidence that
gates help is narrower still: feeding a tool's findings back into the agent's loop cuts what that
tool flags (see [Evidence](#evidence-do-gates-and-rules-help)); whether smell-specific gates
improve real agent PRs is unmeasured.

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

## Smells and the tool that catches each

| Smell | Caught by | Gap |
|---|---|---|
| Long function, many branches, deep logic | `C901`, `PLR0912`/`0915`/`0911` | Thresholds are conventions |
| Long parameter list, flag arguments | `PLR0913`, `FBT` | |
| Large file | tidy (800 lines) | |
| Primitive obsession | Review; the decider skill's value types | No tool |
| Magic numbers | `PLR2004` | |
| Dead code | `F401`/`F841`, mutation testing (`no tests` mutants), the coverage of contracts | No vulture in the gate yet |
| Duplicated code | Review; mutation testing exposes copies that tests don't cover | Ruff doesn't detect it; token clone tools (pylint `duplicate-code`, jscpd) are argued to miss the same-logic-different-words copies agents write, so none is in the gate |
| Swallowed errors | `BLE001`, `E722`, `S110` | |
| Untyped code, `Any` | basedpyright `recommended`, `reportAny`, `reportExplicitAny` | |
| Mutable shared state | Frozen dataclasses; `B006`/`B008`/`RUF012` | Freezing is shallow |
| Feature envy across layers | Import Linter | Within a layer: review |
| Stale or wrong comments | tidy (history, commented-out code), the comment rule | Truth of prose: review |

## Agent smells

What agents do that humans less often do, and the check for each. Measured in 2025–2026 studies
of agent PRs and frontier agents (each a single preprint; details in the evidence table below):
new lint findings in about a quarter to a third of PRs, mostly convention-level; reimplementing
existing logic; and code that grows more verbose and more complex with every iteration. The rest of
this list is practitioner experience, not measurement: no study has yet counted broad excepts,
`Any`, dead code, stale comments, dependency sprawl or tautological tests in agent Python.

- **Duplication instead of reuse.** Agents re-implement a helper that exists two files away: on
  one repository, new agent functions were about 1.87× more similar to existing ones than new
  human functions. The copies are mostly the same logic in different words, which token-based
  clone detectors (pylint `duplicate-code`, jscpd) are argued to miss, and duplicate-code was not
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
- **Unrelated refactoring and new dependencies.** Both are banned in AGENTS.md as plain "don't"
  rules, the one kind of rule-file line with (fragile) evidence of helping.

## Evidence: do gates and rules help?

| Lever | What was measured | Result | Strength |
|---|---|---|---|
| Lint and security feedback in the loop ([2508.14419](https://arxiv.org/abs/2508.14419)) | GPT-4o, Pylint and Bandit findings fed back up to 10 rounds | Flagged samples: readability > 80% → 11%, reliability (incl. broad-except) 55% → 11%, security > 40% → 13%; correctness up about 10 points | Not agentic, one model; the same tool guides and scores |
| Located findings for Claude Code ([2611.29162](https://arxiv.org/pdf/2611.29162)) | 31 planted rule violations in 25 PRs, three Claude models | Repair rate roughly doubled (e.g. 46% → 90%); without a deletion check, agents removed the feature in far more runs | Vendor's own checker; planted defects, few Python PRs |
| Context files, AGENTS.md ([2602.11988](https://arxiv.org/abs/2602.11988)) | SWE-bench-style resolution | Agents follow them (tools named, more tests run) but resolution moved −2% to +2.4%, not significant; cost +19–23% | Pass rate only, not quality |
| Rule sets for Claude Code ([2604.11088](https://arxiv.org/html/2604.11088)) | 58 SWE-bench Verified tasks, Opus 4.6 | Any rules beat none, but random rules tied curated ones; removing "don't refactor unrelated code" cost 20 points | Small sample; baseline itself varied by 10 points |
| Anti-slop prompt ([SlopCodeBench](https://arxiv.org/html/2603.24755)) | Verbosity and erosion over iterations | Starting verbosity −28–36%, erosion −34–58%; the degradation rate unchanged; cost +12% | Benchmark, authors' own metrics |

What follows for this template:

- **The hooks are the part with evidence.** `after-edit.sh` feeds Ruff's findings back after every
  edit and `before-stop.sh` feeds basedpyright and pytest before the agent can stop: the
  feedback-in-the-loop shape that measurably cut lint findings. The full gate still runs in CI.
- **AGENTS.md shapes process, not quality.** Keep it short, written by a human, and heavy on plain
  "don't" rules; the gates, not the prose, are what hold quality.
- **No gate here is evidenced against a specific smell** beyond what its own tool flags. Vulture,
  deptry, mutation testing and clone detection have no agent-specific studies; the checks most
  likely to catch what lint misses (semantic duplicate search, complexity concentration tracked
  over time, a deleted-behavior check) are untested as gates. None is added until it is.

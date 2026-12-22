# Test quality

How this template tells a strong test from a weak one when agents write most of the tests, and what
the research (December 2026) says behind each choice. Sources are in [sources.md](sources.md#test-quality);
the full report is `python-07-test-quality.md` in the research notes.

## The rules in short

| Weakness | What catches it here | Strength |
|---|---|---|
| An assertion that can't fail (`assert True`, `assert x == x`, `assert (a, b)`) | `tidy`, in the gate | Blocks the merge |
| A mock in a test of the pure core | `tidy`, in the gate (`tests/core/` may not import `unittest.mock`, `mock` or `pytest_mock`, or take `mocker` or `monkeypatch`) | Blocks the merge |
| A test that runs the code but would not notice it breaking | mutmut on the modules a PR changes | Blocks the merge |
| An expected value copied from what the code does today | Expected values come from the spec, the contract scenarios or the transcribed table in `tests/laws.py`; mutation testing | Review, then mutation |
| A property whose inputs never reach the edge | Strategies drawn relative to the boundary (`balance_and_amount`); a deliberately broken version must fail | Review |
| A simulation too weak to see a race | `test_the_simulation_catches_a_store_without_the_length_check` | Blocks the merge |
| Coverage as a target | Not used as a gate | — |

## Mutation testing: mutmut, not Cosmic Ray

- **Why mutmut is fast.** A first "stats" run records which tests reach which function; each mutant
  then runs only those tests, in a forked process. Whole package here: 251 mutants, all killed,
  in about 7 s on an Apple M4 Pro.
- **Diff scope is ours to build.** mutmut has no "changed since the base branch" mode. Its cache only
  re-tests functions changed since its own last run, and git is used only to invalidate that cache.
  So `tools.gate mutants BASE` takes `git diff BASE...HEAD`, maps each changed file to a mutant-name
  glob (`ledger.core.money.*`) and reads `mutmut results` itself, because `mutmut run` exits 0 with
  survivors. Scoping is per module, not per line: a one-line change re-tests its whole module, which
  is still seconds.
- **Cosmic Ray scopes by line** (`cr-filter-git` skips mutations outside lines changed against a
  branch), but it still builds the full session first, and it is a second tool with its own config.
  Not worth switching for a core this small; reconsider if mutating whole modules gets slow.
- **Equivalent mutants are handled by hand.** Neither tool finds them automatically. mutmut offers
  `# pragma: no mutate` (line, block or region), `do_not_mutate_patterns` and
  `disable_mutation_types`; `tidy` requires a reason on every pragma. mutmut 3.5's
  `type_check_command` drops type-invalid mutants but supports only mypy and pyrefly, so it is not
  wired here (the template uses basedpyright), and it can also drop some valid mutants.
- **A local green is not a CI green.** The same commit can show a mutant killed locally and
  survived in CI (seen on a test project: stale `mutants/` state from an earlier run without the
  database is one possible cause). CI's `mutants` job is the verdict; delete `mutants/` before a
  local run that should match it.
- **An exhaustive `match` breeds equivalent mutants.** A `case X(): pass` arm for a variant a
  predicate ignores keeps the `match` exhaustive (no `case _:`, docs/code-quality.md), and mutmut
  reports removing it as a survivor. Mark the arm `# pragma: no mutate -- exhaustive match arm`.
- **A mutant only a random draw kills is a survivor.** Hypothesis rarely draws the inputs where a
  boundary bug shows (a century's leap day, the last value of a range), so the same mutant can die
  on one run and survive the next (seen on a test project: civil-date code whose `// 36_524`
  mutant only era-end days expose). Pin the inputs that kill it: `@example` or a parametrized list
  of boundary values, or, when the domain is small, every value (one 400-year Gregorian cycle is
  146,097 days and takes a fraction of a second). A fix is done when two mutation runs in a row
  agree.
- **One equivalent mutant on a line with useful ones.** `# pragma: no mutate` switches off every
  mutant on its line, the ones that would catch real bugs included. Rewrite the expression instead
  so the equivalent mutant no longer exists, or move the equivalent part onto a line of its own and
  mark only that line.
- **Every non-killed status fails the gate**: `survived`, `no tests`, `timeout` and `suspicious`.
  A timeout is not a kill.

## Coverage is not a gate

The largest study of the question (Inozemtseva and Holmes, ICSE 2014: 31,000 suites over five Java
systems of up to 724,000 lines) found only a low to moderate correlation between coverage and fault
detection once the number of tests is controlled for, and that stronger coverage criteria (decision,
modified condition) added no insight. Coverage shows what is untested; it says nothing about whether
the tests that run would notice a fault, which is exactly how an agent's weak tests reach 100%. That
is why this template gates on mutation of the changed code and not on a coverage number.

Not verified in this round (sources could not be fetched): the studies relating mutant kills to real
faults (Just et al., FSE 2014) and coverage criteria to fault revelation (Chekam et al., ICSE 2017).

## Assertion counts are a weak signal

Counting assertions per test does not measure strength. In a study of LLM-written Java tests
(GPT-3.5, GPT-4, Mistral, Mixtral, CodeLlama), 92.8–99% showed "assertion roulette" (several
unexplained assertions), a style smell that says little about whether a test can fail. A widely
quoted claim that up to 77% of LLM tests have no assertions did **not** survive verification. So the
template checks only what is cheap and certain (an assertion that cannot fail) and leaves strength
to mutation testing.

## What studies say about LLM-written tests

- **Oracles follow the code, not the intent.** Asked for an assertion, GPT-3.5 tracked what the code
  actually did; on buggy code its accuracy fell by 8–9 points (24 Java projects, arXiv 2410.21136).
  A test generated from buggy code locks the bug in. Write expected values from the spec first.
- **Agents mock more.** Across 2,168 TypeScript, JavaScript and Python repositories in 2025, 36% of
  agent commits that changed tests added mocks, against 26% for other commits (Hora and Robbes, MSR
  2026; correlational, fault detection not measured).
- **Agent mocks run, but are not faithful.** On MockBench (165 tasks from Java and Python projects),
  coding agents produced far more executable mocks than plain LLMs but no better behavior fidelity
  or interaction-fault detection. Stub return values and assertion arguments were weakest, and
  models fell back on permissive matchers such as `any()` (preprint, October 2026).

Hence: no mocks in core tests (the core is pure; call it), fakes over mocks in the shell (the
in-memory store is a real implementation of `EventStore`), and no `any()`-style matchers where the
argument matters.

## Hypothesis settings and why

- **In CI** Hypothesis loads a built-in `ci` profile when `CI`, `GITHUB_ACTIONS` and similar are set:
  derandomized, no deadline, no example database, `print_blob`, and the `too_slow` health check
  suppressed. `tests/conftest.py` registers its own `ci` profile with the same settings except that
  `too_slow` stays on, so a strategy that becomes slow fails rather than silently losing examples.
  Derandomizing means a CI failure reproduces from the commit alone.
- **Locally** the deadline is off too (`dev` profile): a slow example on a busy machine is not a
  bug. Hypothesis's own default is 200 ms per example.
- **The example database.** Locally, failures are saved in `.hypothesis/` and replayed first.
  `GitHubArtifactDatabase` can replay CI failures on a developer's machine, but needs CI to upload
  `.hypothesis` as an artifact, a token for private repositories and a read-only local wrapper.
  Not wired: with derandomized CI, the commit already reproduces the failure.
- **Health checks are signals, not noise.** `filter_too_much` means the strategy should build valid
  or boundary inputs directly instead of filtering for them. Suppress a health check only on one
  test, with the reason in a comment (the simulation suppresses `too_slow` because each example runs up
  to 40 steps by design).
- **Aim strategies at the boundaries.** 100 random examples (the default) almost never hit "withdraw
  exactly the balance". Draw the amount relative to the balance, as `balance_and_amount` does.
- **Stateful tests.** `RuleBasedStateMachine` runs rules in sequence, `@invariant` checks after every
  step, and a failure shrinks to a short program you can paste into a regression test. Keep
  `__repr__` of the state readable or that program won't be.

## CrossHair: bug-finding, never a gate

CrossHair's own documentation says that no counterexample "does not guarantee that the property
holds". It analyzes only deterministic code, only top-level functions and classes, may get wrong
code that depends on identity (`x is y`), and its sandbox does not stop C extensions from doing I/O.
Its case studies page documents no real-world bug hunts, and the Hypothesis maintainers judged a
CrossHair backend too prone to unpredictable performance to replace random generation; they expect
the two to be complementary. A `hypothesis-crosshair` backend exists (`@settings(backend="crosshair")`)
but is not wired here: the plain-function laws in `tests/laws.py` already give one law two checkers
without it.

So CrossHair stays a non-blocking CI job over a small, collection-free pure core, where it is fast
and has found a seeded bug in under a second (see [deeper-verification.md](deeper-verification.md)).

## Ports, time and test doubles

- A test never picks a port and hopes it stays free: it binds port 0 and reads back the port it got.
- A test waits for an event (a line, a signal, a response, a state), not for a time.
- Many small database writes in a test's setup go into one transaction.
- A double that stands in for another program's answers comes from that program's real output:
  generate the fixtures with a command kept in the repository and check that they are current;
  never write them by hand.

## Open questions

- Measured diff-scoped run times and equivalent-mutant rates for mutmut against Cosmic Ray on a
  typical Python codebase.
- What a reasonable mutation-score threshold is for agent-written code (this template requires
  zero survivors on changed modules, which works while the core is small).
- Whether late-2026 frontier models still write implementation-following oracles and over-mock in
  Python, and whether instructions in agent config reduce it.

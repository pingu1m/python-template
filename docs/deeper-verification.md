# Deeper verification

**Status:** the template ships **running, CI-checked examples** of the techniques Python supports
well: a deterministic concurrency simulation, laws searched symbolically by CrossHair,
diff-scoped mutation testing, and a **differential test against a proved Lean model** (see
[Running examples](#running-examples)). The Lean model's laws are proved; the Python core is tied to
them by testing, not proof. Projects get the Lean model only when they ask for it
([The formal model is opt-in](#the-formal-model-is-opt-in)). A verified Rust core via PyO3 is
described below but not wired.

## The Python proof boundary

No tool proves arbitrary Python:

- **Nagini** can prove specified properties of a restricted, statically typed subset (no
  reflection or dynamic code). It supports Python 3.12–3.14, and float support is weak, so it suits
  small discrete kernels. Worth a pilot; not wired here.
- **CrossHair** searches for counterexamples symbolically. Its documentation says plainly that a
  clean run is not a proof ("the absence of a counterexample does not guarantee that the property
  holds"). That is why this template treats it as bug-finding and never blocks a
  merge on it.
- **deal**'s verifier describes itself as permanently experimental and working on about 1% of code.

So Python's proof story is architectural. When a rule needs a proof, choose one of:

1. **A verified Rust core via PyO3/maturin.** Move stable, high-consequence semantics there
   (authorization decisions, money and quota calculations, canonicalization, protocol transitions,
   carefully specified parsers) and prove them with Kani, Verus or Aeneas → Lean, as the Rust
   template does for this same example. Keep database orchestration, framework glue and fast-moving
   experiments in Python. A Rust theorem does not cover its Python wrapper: test the boundary itself
   (integer ranges, exception translation, serialization, invalid input), return errors rather than
   relying on panics, and treat the maturin build as packaging, not proof.
2. **A Lean model as an oracle (the Cedar pattern).** Keep a small Lean model of the rules with
   kernel-checked theorems, compile it to an executable, and run it against the Python core on
   generated inputs, keeping every disagreement as a regression case. The Rust template does this.
   **This template wires this route**: the same model, copied into `verification/lean-model/`,
   drives `tests/core/test_lean_oracle.py`.

Either way, claim "a verified core inside a tested service", never "a verified Python service".

### What the Lean route claims, exactly

- **Proved** (by Lean's kernel, only standard axioms): eight laws about the *model*:
  `withdraw_conserves`, `deposit_conserves`, `accepted_events_apply`, `balance_stays_in_range`,
  `closed_is_final`, `applied_command_is_no_op`, `zero_amount_is_rejected`, and
  `decide_matches_the_spec`: the model's `decide` equals the contract table, written separately as
  `contractTable`, for every status and command, every rejection code included.
- **Checked about the theorems**: each theorem with hypotheses has a concrete input that satisfies
  them (`LedgerModel/Witnesses.lean`), and 16 deliberately wrong models each break at least one
  theorem (`verification/spec-mutants.sh`).
- **Tested, not proved**: the Python core gives the model's outcome on 60,000 generated commands
  (2,000 fresh accounts × 30), the same inputs and seed the Rust template uses, and the model passes
  every `contracts/ledger/*.scenario` line.
- **Trusted**: each check's trusted base and blind spots are in
  [`verification/TRUSTED-BASE.md`](../verification/TRUSTED-BASE.md).
- **Not covered**: inputs the generator never produces (amounts above `MAX_MINOR_UNITS` and
  malformed input never reach the oracle; `tests/test_cli.py` covers that boundary), the shell, the
  store and concurrency (the simulation covers those). The blind spot is real: Cedar's
  differential testing missed parser bugs because its generators emit only valid input, and a
  non-termination bug because the triggering inputs are rare.
- **Open question**: whether a long nightly differential run (Cedar runs about 6 hours per target
  daily) finds anything the per-PR 60,000 commands miss. Not measured here, so not wired.

This is how AWS's Cedar works: its proofs are about the Lean model, and the production code is tied
to it by differential random testing. Cedar reports about 3 minutes to check all proofs and build
the models per change, and runs its large differential campaigns daily, outside per-PR CI. This
template's model is tiny, so the whole job fits in the per-PR budget.

### Why this route and not a Rust core

The Lean route adds one toolchain (elan, with no Mathlib) and no packaging. A Rust core via PyO3
adds Rust, maturin and a wheel matrix (abi3, plus free-threaded builds), and its proofs stop at the
binding: the boundary still needs its own tests. PyO3 makes that boundary well defined (an int out
of range raises `OverflowError`, never wraps; a panic becomes `PanicException`, a `BaseException`
that `except Exception` won't catch), so a Rust core is the next step when a rule needs a proof
about the shipped code itself, not just about a model. Sources are under "Python verification" in
[sources](sources.md).

## Proofs and agents

Agents may edit code and proof steps. They never weaken a theorem's statement or a law,
strengthen a precondition, add an axiom, a `sorry` or a trusted function, or switch a check off.
`verification/` and `tests/laws.py` are owner-reviewed (CODEOWNERS) and ask before an edit
(`.claude/settings.json`); the `lean` job rejects `sorry` and non-standard axioms.

## The formal model is opt-in

Copier asks `formal_model` when a project is made; the answer defaults to no
([ADR 0002](adr/0002-formal-model-opt-in.md)). With yes, the project gets the Lean model: the
`lean-model` folder, `spec-mutants.sh`, `check-axioms.sh` and the README in `verification/`, the
oracle test `test_lean_oracle.py` in `tests/core/`, the `lean` CI job (a required check), the Lean
evidence in the spec's `decide-matches-spec` row and the Lean rows of
[`verification/TRUSTED-BASE.md`](../verification/TRUSTED-BASE.md). With no, none of that exists.
Either way every project keeps the checks that tie the code to the spec: the laws in
`tests/laws.py` (Hypothesis in the gate, CrossHair in CI), the spec-table law
`decide_matches_the_spec`, the contract scenarios, the concurrency simulation, mutation testing,
the trusted-base table, owner-approved reference rules and the reward-hacking rule below.

Why no is the default, from this template's own runs and its Rust sibling's (study, our runs):
Kani caught one real bug cheaply in Rust (a full-balance withdrawal refused) that the property
tests missed; the Lean model caught no code bug. Its value was showing the theorems were weaker
than the spec: 10 of 16 spec mutants survived until the spec-table theorem was added. The one real
spec bug (concurrent clients losing commands) came from the simulation. Every test drive on a new
domain paid to rewrite the model, its theorems and its spec mutants. AWS's Cedar reports the same
ratio: proofs found 4 bugs, differential and property tests 21 (study). Proof pays where the spec
is objective, slow-changing and costly to get wrong: see [Should this be proved?](#should-this-be-proved).

**Turning it on later:** in the project, `uvx --from 'copier==9.19.1' copier update --defaults
--data formal_model=true`, then resolve any conflicts and make the gate pass; or copy those files
and the `lean` job of the CI workflow from the template by hand. Either way, model your own rules
before you rely on it: the template's model, theorems and spec mutants describe the bank-account example.
Then add `lean` to the required checks ([repository-setup.md](repository-setup.md)).

## Proving the right thing

A proof says "no violation of this statement, under this model of the world", never "no bugs". If
the statement or the model is wrong, the proof is still green and worth nothing. Humans own what is
proved (theorem statements, `expected` in `tests/laws.py`, the model, the scenario files); machines
check the proof text; every proof says what it trusts. Sources: Fabio Akita's review of the limits
of formal proofs, and Anthropic's report on proving large binaries with LLMs
([sources](sources.md#specifications-and-proofs)).

### Should this be proved?

Prove a rule only when every answer is yes:

- The spec is objective: a table, an RFC, a law, not a product opinion.
- It changes slowly: years, not the next quarter.
- An error is costly: money, security, data loss.
- The core is small and isolated: pure, no I/O, a few hundred lines.

If any answer is no, use tests, observability and fast rollback instead. The
article's good fits are kernels, compilers, crypto, decoders, parsers and money contracts; a
business rule that changes in three months is not one.

**Design for verifiability.** Code is provable when it is shaped for it. The useful pattern is a
guard and a proposer: an unproven stage proposes a value, and a small proven guard clips it, so the
law holds even when the proposal is garbage. Proofs are large: about 23 lines of proof per line of
C for seL4 and about 33 for Anthropic's binaries (the article's figures, not re-checked), so keep
the proven part small. The example is already that shape: `decide` is the guard, and the shell only
proposes commands.

**Proof maintenance.** A broken test says behavior changed; a broken proof says the argument's
structure changed, which costs far more to repair. A proof that breaks on most business-rule
changes is in the wrong place: move that rule to tests and record the move in an ADR. Proof repair
is budgeted like any other work; a proof nobody can afford to repair is removed through an ADR,
never left disabled.

**Reward hacking.** An agent told to make a proof close can rewrite the program into one that
satisfies the proof trivially. An agent never changes shipped code, a reference rule or an
assumption only to make a proof or check pass. When core code and proofs change in one PR, the PR
says which inputs now behave differently, and the contract scenarios and the golden corpus pass
unchanged.
Two checks test the theorems themselves: witnesses (`LedgerModel/Witnesses.lean`) show no theorem is
vacuous, and spec mutation (`verification/spec-mutants.sh`) shows a wrong model breaks one.

**What proofs cannot stop.** Most harmful incidents are not proof-shaped: stolen or mishandled
credentials, an upstream fix that sits unreleased for months, a patch applied to the wrong entry
point. [security.md](security.md) and [upgrade-cadence.md](upgrade-cadence.md) handle those.

## Choose by risk

| Tier | Obligations | Tools | Human authority |
|---|---|---|---|
| Routine | Existing contracts kept; strict types; no broad `except` | The template's gates, Hypothesis properties, mutation on the diff | Auto-merge inside approved envelopes |
| Sensitive pure logic | Functional correctness of parsing, arithmetic, state transitions | Laws + CrossHair; stateful Hypothesis; a Lean oracle | Review new or weakened laws and assumptions |
| Proof-grade kernels | Refinement to a trusted spec | Rust core via PyO3 with Kani/Verus/Lean; Nagini pilot on a discrete kernel | Review boundaries, assumptions, the wrapper |
| Concurrent, async, distributed | Safety under interleavings, retries, cancellation | Deterministic simulation (state machines, injected clock, fake stores); TLA+ or P models | Escalate outside validated envelopes |

## Running examples

Each of these runs in CI on the bank-account example; CrossHair, mutation testing and spec mutation
run after the merge ([landing.md](landing.md#the-slow-lane)). Copy the pattern for your own domain.

| Technique | Where | CI job | What it establishes |
|---|---|---|---|
| Laws, written once | `tests/laws.py` (`withdraw_conserves_value`, `deposit_conserves_value`, `decide_matches_the_spec`, `accepted_events_always_replay`) | `gate` (Hypothesis) and `crosshair` | No counterexample in the sampled inputs, and none on the paths CrossHair explored |
| Equivalence to a reference | `decide_matches_the_spec`: the rules equal `expected`, transcribed from the spec table with plain integer arithmetic | both | For every status and command kind, the code does what the table says (searched, not proved) |
| Deterministic simulation | `tests/shell/test_simulation.py`: a Hypothesis state machine where two clients race on one store | `gate` | Under the interleavings tried: the history replays, no reported command is lost or stored twice, and every append extends the history it was decided on |
| The simulation's own check | `test_the_simulation_catches_a_store_without_the_length_check` | `gate` | The simulation fails against a store without optimistic concurrency, so a green run means something |
| Mutation testing | `uv run --group mutation python -m tools.gate mutants <base>` (mutmut on changed modules) | `mutants` (`verify-main.yml`, after the merge) | The tests notice deliberate breakage in the changed files |
| Lean reference model | `verification/lean-model/` (model, 8 theorems, compiled oracle; the Rust template carries the same directory) | `lean` | The spec's laws, kernel-checked, with only standard axioms (`check-axioms.sh`) |
| Theorem witnesses | `verification/lean-model/LedgerModel/Witnesses.lean` | `lean` | Every theorem's hypotheses hold for at least one concrete input, so none is vacuous |
| Spec mutation | `verification/spec-mutants.sh`: 16 wrong models (wrong limits, wrong effects, changes after close, and each of the seven rejection codes swapped) | `lean` | Each wrong model breaks at least one theorem, so the theorems are strong enough to notice it |
| Differential test against Lean | `tests/core/test_lean_oracle.py`: `test_python_core_agrees_with_the_lean_model` (60,000 commands) and `test_the_lean_model_passes_every_ledger_scenario` | `lean` | The Python core agrees with the proved model on every sample (Cedar pattern; evidence, not proof) |
| The differential test's own check | `test_the_differential_test_catches_a_core_that_refuses_a_full_withdrawal` | `lean` | A core with the edge-value bug the history properties miss disagrees with the model |
| Strict boundary | `tests/test_cli.py`: 15 rejection cases (coerced strings, floats, bools, null, NaN, Infinity, negatives, `2^64`, unknown fields and commands) | `gate` | Untrusted input that Pydantic's default mode would coerce never reaches the core |

Local commands:

```bash
uv run pytest tests/shell/test_simulation.py
cd verification/lean-model && lake build && ../check-axioms.sh AxiomCheck.lean && cd ../..
verification/spec-mutants.sh                      # about a minute
uv run pytest tests/core/test_lean_oracle.py -v   # skips when the oracle is not built
uv run --group symbolic crosshair check --analysis_kind=asserts --report_all tests/laws.py
uv run --group mutation python -m tools.gate mutants origin/main  # changed since main
uv run --group mutation mutmut run && uv run --group mutation mutmut results   # everything
```

## What building these taught us

Setting the examples up for real surfaced problems that documentation alone would not have:

1. **A weak simulation passes a broken store.** The first state machine let each client submit,
   load and append as separate random rules, and only checked that the history replayed and nothing
   was lost. Against a store with no length check it found the bug in 6 of 20 runs at 200 examples.
   Two changes made it reliable: every step does real work (each client works through a generated
   command list, as in the Rust simulation), and a sharper invariant: **every append must land on
   exactly the history it was decided on**. With both, it finds the broken store in 20 of 20 runs at 50
   examples, in well under a second. Always test the simulation against a deliberately broken
   implementation.
2. **The simulation catches the real spec bug.** Reintroducing version 1's retry rule ("any id
   lower than the last applied one is a retry") fails the simulation and one unit test; all the
   single-writer properties still pass. Single-writer evidence says nothing about races.
3. **Sampled properties miss edge values unless you aim them.** The deliberate bug "reject a
   withdrawal of exactly the balance" passes every history-based property, as it did in Rust:
   random amounts almost never equal the balance. Drawing amounts relative to the balance
   (`balance_and_amount`) makes the law-based property catch it every run.
4. **CrossHair is fast on a small pure core.** It found that same bug in under a second with a
   concrete counterexample (`decide_matches_the_spec(1, 1, 2, 1)`: open, balance 1, withdraw 1) and
   reports the other laws "confirmed over all paths". Keeping the rules on a small `Status`, free of
   collections, is what makes that possible, the same lesson as Kani in Rust.
5. **CrossHair's Hypothesis mode wasn't there.** The pinned CrossHair has no `hypothesis` analysis
   kind, so the laws are plain functions with leading `assert`s as preconditions (the `asserts`
   kind), called by Hypothesis tests in the gate. One law, two checkers.
6. **mutmut found real gaps on its first run.** 216 mutants: 16 survived and 8 had no tests. Six
   were real test gaps (the CLI's error text, conflict and corrupt-history rendering, the spelling
   of multi-event outcomes, an overflowing stored deposit, `handle` returning a conflict, an
   untested `main`); one was an equivalent mutant (deleting `case _: return None` changes nothing,
   because Python returns `None` anyway), marked `# pragma: no mutate -- reason`. The whole
   package gives 251 mutants, all killed, in about 7 s on an Apple M4 Pro.
7. **mutmut needs care with a `src/` layout.** It copies only the configured source paths into
   `mutants/` and puts them first on the path, so mutating part of the package hides the rest
   (`No module named ledger.cli`); mutate the whole package and select changed modules by name
   glob. It renamed its config keys between releases (`paths_to_mutate` → `source_paths`), and
   `mutmut run` exits 0 even with survivors, so the gate reads `mutmut results` itself.
8. **Pydantic's strict mode is the boundary, not the default.** Strict mode with `extra="forbid"`
   rejects `"5"`, `5.0`, `true`, `null`, `NaN`, `Infinity` and unknown fields. The Rust template's
   text parser accepts `1 open 5` and ignores the extra word; this boundary rejects the equivalent
   JSON. Whether that is allowed is a spec question, which the two parsers answer differently.
9. **The Lean oracle cost almost nothing to reuse.** The model needed no change beyond comments:
   Python's `Amount` is bounded at `2^64 - 1` like the model's `maxAmount`, and both spell outcomes
   the way the scenario files do, so Lean's `Nat` and Python's `int` never disagree spuriously. A
   cold `lake build` takes about 17 s after the toolchain download; the three tests take about
   1.5 s.
10. **The differential test catches the edge bug the properties miss.** The deliberately broken
    core (refuse a withdrawal of exactly the balance) disagrees with the model on the generated
    inputs, which draw small amounts, so balances often equal the amount. The test checks that it
    does, so a green run means something.
11. **Python's pipe handling avoids the Rust harness's deadlock.** The first Rust differential test
    deadlocked writing all input before reading output. `subprocess.run(input=...)` reads and
    writes together, so the Python test sends all 60,000 lines in one call.
12. **A skipped test is not a passing one.** Locally the oracle tests skip when the model is not
    built, so the gate stays fast and needs no Lean. CI's `lean` job sets `LEDGER_LEAN_ORACLE`,
    which turns a missing oracle into a failure rather than a silent skip.
13. **The toolchain download can fail where CI doesn't.** `releases.lean-lang.org` timed out from
    one development machine; the same release from GitHub (`leanprover/lean4` releases, about
    640 MB) worked, linked with `elan toolchain link`. Another `lean` command earlier on `PATH`
    (an unrelated tool) is harmless because `check-axioms.sh` calls `lake env lean`.

## Other checks worth adding when they apply

- **Nagini** on one small discrete kernel, with an explicit trust statement. It needs Java 11+
  and Python 3.12–3.14, and under its default float encoding almost nothing about floats can be
  proved.
- **A verified Rust core via PyO3/maturin** when a rule needs a proof about shipped code: test
  `OverflowError` at `2^64`, `-1` and the `i64` limits, prove panic-freedom (a panic surfaces as a
  `BaseException`), and budget for the wheel matrix.
- **Typeguard** with `ALL_ITEMS` in tests at a boundary you don't control; beartype only as cheap
  diagnostics (it samples one item per container level).
- **An injected clock and deterministic fakes** for async code; test duplicate delivery,
  cancellation before and after side effects, retries and shutdown.
- **pandera** schemas and numerical properties (shapes, units, NaN policy, tolerances) for data and
  ML code.
- **Runtime monitors** that check production behavior against the spec's invariants.

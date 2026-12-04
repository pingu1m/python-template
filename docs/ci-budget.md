# CI budget

**Status:** the template's CI runs the gate, the Lean model with its differential test,
diff-scoped mutation testing and a non-blocking CrossHair job. The budget rules, caching and
deferred-check machinery below apply as volume grows.

## What the template costs today

| Where | What | Time |
|---|---|---|
| Local, every edit (hook) | Ruff format + check | well under a second |
| Local, before stopping (hook) | Ruff, basedpyright, pytest, Import Linter, tidy, spec-evidence | about 4 s |
| Local, full gate | 9 gates | about 4 s (format and lint 0.0 s, types 0.9 s, tests 2.5 s, imports 0.1 s, audit 0.2–1.3 s) |
| Local, mutation on the whole package | 251 mutants, all killed | about 7 s (Apple M4 Pro) |
| Local, CrossHair on the laws | 4 laws | under 1 s |
| Local, Lean model | cold `lake build` after the toolchain download; three oracle tests | about 17 s; about 1.5 s |
| CI, per job | gate, lean, mutants, crosshair | under a minute each, mostly setup |

Keep it there: no CI job should take more than a few minutes. If one grows, split or scope it
before adding runners.

## Targets (design targets, not benchmarks)

| Lane | Eligibility | Blocking evidence | Budget |
|---|---|---|---|
| Fast | Local change inside approved semantics | Strict types, boundary fixtures, unit and property tests, policy checks | 3–5 min elapsed; ~6 runner-min |
| Extended | Stateful, serialization, numerical or meaningful logic changes | Fast + extended properties, mutation on the diff, bounded CrossHair | 10–20 min; ≤ 30 runner-min |
| Proof | Changes to an approved verified kernel (a Rust core or Lean model) | Re-checked theorem, assumption diff, wrapper conformance, artifact identity | Per component; fail closed on timeout |
| Human | Spec, security policy, FFI, dependency exceptions, unexplained uncertainty | Evidence bundle + approval | Queued by risk, never forced into the quota |

At 3,000 PRs a day, 6 runner-minutes each is about 300 runner-hours; if 10% also need an extended
run (+30 runner-minutes each) the total is about 450 runner-hours, roughly 19 runners kept busy.
Plan with your own rates.

- **Per symbolic or proof obligation:** 30 seconds normally, 120 seconds hard limit in the fast
  lane. Over the limit the result is `inconclusive`: split it, repair it, or queue it. Never a pass.
- **Mutation:** no global score threshold until equivalent mutants are triaged; the template fails
  on any survivor in the changed files and marks equivalent mutants with a reasoned pragma.
  Planning number: 200 mutants × 2 s ≈ 400 runner-seconds.

## What saves time, from safest to riskiest

| Kind | Examples | Assurance lost |
|---|---|---|
| Exact reuse | uv's cache keyed by the lockfile; one locked environment shared by every gate | None, if cache keys are complete and the producer is trusted |
| Scoping | Mutation on changed modules only; CrossHair on the laws, not the whole package | None for the changed code; unchanged code relies on earlier runs |
| Probabilistic omission | Predictive test selection; bounded Hypothesis, simulation and symbolic budgets | Some; never in place of a required check |

Evidence for the numbers: Meta's predictive test selection halved test cost while keeping over
99.9% of faulty changes caught; Anthropic reports agentic coding multiplied its CI jobs 25x in six
months.

## Never count these as merge evidence

- A CrossHair run that timed out, or any clean CrossHair run as a proof.
- Hypothesis runs with the example budget turned down for speed.
- Predictive test selection in place of a required check.
- Timeouts or exhausted budgets.

## Python build hygiene

- One locked environment per job (`uv sync --locked`), restored from uv's cache; never `pip install`
  ad hoc in CI.
- Hypothesis is derandomized in CI (`tests/conftest.py`), so a failure reproduces from the commit;
  locally it explores new examples every run and keeps failures in `.hypothesis/`.
- Run tests in parallel (`pytest-xdist`) only when the suite is slow enough to pay back the worker
  start-up; this one isn't.

## Batching and deferred checks

- Merge-queue batches of about 5. With a 2% per-change failure rate a batch fails about 10% of the
  time and finding one culprit takes about 3 bisection steps; shrink batches when failures rise.
- Checks that run after merge can't vouch for a change retroactively. Keep a "last fully verified"
  marker: nothing deploys until its deep checks pass; a failure freezes everything built on the
  change, bisects, and reverts or quarantines it.

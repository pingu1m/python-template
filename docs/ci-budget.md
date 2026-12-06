# CI budget

**Status:** the template's CI runs the gate, the Lean model with its differential test (in projects
only with Copier's `formal_model`; [deeper-verification.md](deeper-verification.md#the-formal-model-is-opt-in)),
diff-scoped mutation testing, a non-blocking CrossHair job, the Postgres store tests
(`store-integration`) and the image build (`package`). `verify-main.yml` reruns all of it after
each merge and moves `verified`. The budget rules, caching and
deferred-check machinery below apply as volume grows.

## What the template costs today

| Where | What | Time |
|---|---|---|
| Local, every edit (hook) | Ruff format + check | well under a second |
| Local, before stopping (hook) | `uv run python -m tools.gate fast`: Ruff, basedpyright, Import Linter, pytest, tidy, spec-evidence | about 9 to 11 s on an Apple M4 Pro at load average 8 |
| Local, every commit (git hook, after `just hooks`) | Merge markers, files over 512 KB, private keys, gitleaks on the staged diff, `uv lock --check` when a lock file is staged, Ruff format and check and typos on the staged files; check only | 0.35 to 0.41 s (budget 2 s) |
| Local, every push (git hook) | `gate fast`, the same set as the Stop hook | 9 to 10 s (budget 30 s) |
| Local, full gate | 13 gates, `openapi` and `replay-check` included | about 9 s on an Apple M4 Pro with warm caches, 12 to 14 s on a first run; tests about 5.5 s without a database (the Postgres tests skip) |
| Local, mutation on the whole package | 1,049 mutants, all killed, with a local Postgres | about 18 s (Apple M4 Pro) |
| Local, CrossHair on the laws | 4 laws | under 1 s |
| Local, Lean model (with `formal_model`) | cold `lake build` after the toolchain download; three oracle tests | about 17 s; about 1.5 s |
| CI, per job | gate, mutants, crosshair, store-integration, package, and lean with the Lean model | under a minute or two each, mostly setup |

Git hooks are fast feedback only. `--no-verify`, `SKIP=` and hooks never installed skip them, and
some agent tools skip them by default (Aider, the Codex app's commit button, Cursor's Source Control
panel), so nothing counts on a hook having run: the required CI checks are the gate. If the push
hook grows past 30 s warm, move the slow part to CI; never sample or skip inside the gate.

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

The evidence for test selection and caches is under
[Budget at high PR volume](#budget-at-high-pr-volume).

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

## Budget at high PR volume

### Targets

- Keep the required gate at or under **10 minutes wall time**, and track the **p95** as well as
  the median. The 10 minutes is guidance, not an experiment: DORA puts an "upper limit of about
  10 minutes" on commit-stage feedback (official), XP's ten-minute build is practitioner advice
  (guideline), and Meta designed its test selection to report within 10 minutes (study,
  self-reported). Google found no magic threshold: every cut helps, and predictability matters on
  its own, because developers decide whether to switch tasks by how long they *expect* a build to
  take (study: Jaspan and Green, IEEE Software 2023, read through a summary).
- Agents raise the volume, not the design: Anthropic reports 25x more CI jobs in six months from
  agentic coding, and had to rebuild its test-impact service to keep up (vendor report on its own
  CI). Budget the **queue** (wait from enqueue to merge, p50 and p95), not only each job.

### The shape large operators use

Google, Meta, Uber, BMW, GitHub and Shopify all run the same three stages (study, mostly
self-reported):

| Stage | What runs | In this template |
|---|---|---|
| Fast pre-merge gate | Selected checks; slow, heavy and flaky tests move off the blocking path | `pull_request`: `gate`, `lean` (with the Lean model), `mutants` (changed files only); `crosshair` never blocks |
| Merge queue | The gate again, on the PR plus every PR ahead of it | `merge_group`: `gate`, `lean` (with the Lean model), `crosshair` |
| Full post-merge run | Everything selection skipped; a failure triggers bisect and revert | `push` to `main`: `verify-main.yml` runs all of `ci.yml`, `mutants` on the push included, then fast-forwards `verified` ([release.md](release.md#the-watermark-last-fully-verified)) |

`ci.yml` cancels a superseded run on a PR branch; `verify-main.yml` never cancels: every merge gets
its own post-merge run, so a failure points at one merge and bisection has a finished run on each
side.

The suite is small enough to run in full before merge, so nothing is selected yet and the
post-merge run repeats the gate. The template has no scheduled jobs; deep checks (mutation over
the whole package, long Hypothesis or CrossHair runs) belong on a schedule, never on the PR path.

### Jobs and timeouts

Every job in `.github/workflows/ci.yml` has `timeout-minutes`. Measured on the last 15 successful
runs (2026-12-04, wall time per job, setup included):

| Job | Required | `timeout-minutes` | Measured |
|---|---|---|---|
| `gate` | yes | 10 | 24–33 s, median 26 s |
| `lean` (only with the Lean model) | yes | 10 | 34–50 s |
| `mutants` | once PRs are flowing ([setup](repository-setup.md)) | 15 on a PR, 30 on a push to `main` | 11–37 s (pull requests and pushes to `main`) |
| `crosshair` | no (`continue-on-error`) | 10 | 11–19 s |
| `store-integration` | no (its result is in the evidence bundle) | 10 | 32–34 s (Postgres service, squawk, the whole suite) |
| `package` | no (its result is in the evidence bundle) | 15 | 35–37 s (image build, provenance, SBOM, OCI archive) |
| `evidence` | no (runs after the others, bundles their results) | 5 | 13–18 s |

The new rows, and `mutants` at 1 min 34 s to 2 min 33 s when a PR touches most of the package
(1,049 mutants against a Postgres service), are from the three CI runs of the PR that added the
service shell (2026-12-05); a ride that renamed the whole package measured 3 min 17 s on its PR
and 2 min 31 s on `main` (study, one run each). `verify-main.yml` runs the same jobs once per
merge, `mutants` over the push included (30-minute ceiling).

`generated-project`, the template's own workflow (Copier leaves it out of projects), is not a
required check, with a 15-minute ceiling, not measured yet: it makes two projects from the commit
with Copier, one with the Lean model and one without (`formal_model`), checks that only the first
has Lean files, and runs each project's `uv run python -m tools.gate ci`. It runs on pushes to
`main` and on PRs that change what Copier reads or the gate checks (`copier.yml`, `*.jinja`,
`docs/`, `specs/`, `verification/`, `tests/`, `AGENTS.md`, `tools/`, `.claude/`, `.github/`).

`mutants` keeps its 15-minute ceiling: a large diff mutates more code, and the measured runs are
far below 10 minutes.

### Levers, in order

1. **Test selection** is the biggest lever once the suite is big. Meta runs under a third of the
   dependency-selected tests, halves test cost and still catches over 99.9% of faulty changes
   (study, self-reported). It works only because a full post-merge run catches what selection
   missed: Google's fixed per-commit budget caught only 40% of failing commits before merge
   (study). Never count selection as merge evidence (below).
2. **Caches** cut 10–30% of wall time at the median in independent reports, not the 2–8x vendors
   quote (study, self-reported). Reuse is safe only for reproducible builds; let **only CI on
   `main` write a shared cache**, and PR and agent jobs read it (official: Bazel's docs).
3. **Shard** only when a stage breaks its budget, and split by measured duration.

### Flaky tests (policy to adopt when flakes appear)

The template's tests have no retries; a flake is a bug. When flakes appear, do what Uber and Slack
describe (study, self-reported):

- Detect automatically: a test that fails, then passes an identical retry, is flaky; so is one
  that fails once in a sliding window of recent runs.
- Move it off the blocking path but **keep running it**, and file it to the owning team (from
  `CODEOWNERS`) automatically.
- Bring it back automatically after N consecutive passes. No source gives N; pick one and write
  it down.
- Never quarantine critical tests: spec properties, laws, contract scenarios and, with the Lean
  model, the oracle test.

### Merge queue and revert (recommendations)

- At 1,000 PRs a day (about 42 an hour) with 10-minute CI, one build at a time clears about 6 an
  hour. Raise the queue's **build concurrency** and **merge group size** as volume grows; GitHub
  allows 1–100 of each (official: GitHub docs). Uber's serial-queue simulation shows why (study).
- Keep "Only merge non-failing pull requests" on until flakes stall the queue.
- Revert automatically after merge only on **evidence**: rerun to rule out a flake, find the
  culprit, then open a revert PR through the same queue. Plain bisection of a failed batch often
  blames the wrong PR; Google's SafeRevert reverts only when CI has enough evidence of the culprit
  (study, ICST 2024).
- Track two cost numbers: runner-minutes per merged PR, and builds per merged PR (Uber's metric,
  which shows retries, re-queues and speculation).

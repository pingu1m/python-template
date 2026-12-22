# The verification stack

Every guardrail in this template, strongest first. The rule behind it: when an agent repeats a
mistake, turn it into a check lower in this list rather than another sentence in `AGENTS.md`.

```
              ▲  weakest: the agent can ignore it
   7  Guidance          AGENTS.md · docs/ · decider-core skill · ADRs · example code
   6  Human ownership   specs/ + contracts/ (owner approves) · CODEOWNERS · PR relation declaration
   5  Agent harness     permissions (deny / ask) · hooks after every edit and before stopping
   4  Behavior evidence unit tests · properties · laws · contracts · simulation · mutation · spec-evidence
   3  Model and search  CrossHair over the laws · opt-in: a Lean model (proved) tied to Python by a differential test
   2  Lints + structure Ruff · Import Linter · tidy · typos · zizmor · licences · pip-audit · gitleaks
   1  Types             basedpyright recommended, no Any · exhaustive match · unions · frozen dataclasses
              ▼  strongest: hardest to get past
```

Python has no layer that is impossible to get past the way Rust's compiler is: the type checker is
a separate tool that can be suppressed line by line. That is why every suppression needs a reason
(tidy), why unused suppressions fail (Ruff `RUF100`, basedpyright
`reportUnnecessaryTypeIgnoreComment`), and why file-level switches are rejected outright.

## What each layer stops

| Layer | Stops | Can it be bypassed? |
|---|---|---|
| 1. Types | `Any` written or inferred; impossible states (unions); unhandled variants (exhaustive `match`); ids mixed with amounts (`CommandId` and `Amount` classes); ignored error branches (union returns); missing `@override` | Only by a suppression, which needs a reason and fails when unused; `# type: ignore` is switched off |
| 2. Lints and structure | Bare and broad `except`; security smells (`S`); complexity over 10, more than 5 arguments, 12 branches, 6 returns, 50 statements; missing public docstrings; `print`; relative imports; core imports of the shell, Pydantic or I/O, clock, randomness and network modules; files over 800 lines; suppressions without a reason; assertions that cannot fail; mocks in core tests; to-dos without an issue; commented-out code; change-history comments; undocumented constants; the guard config being removed; invisible zero-width and bidirectional characters; an `AGENTS.md` over 200 lines; known-vulnerable dependencies; licences outside the allow-list; workflow weaknesses such as template injection and persisted credentials (zizmor); committed secrets (gitleaks, CI only); typos | Only by editing the gate config, which is owner-reviewed and denied to the agent |
| 3. Model and search | A law in `tests/laws.py` that fails for some input CrossHair can reach within its time box; with the Lean model, a Python outcome that differs from it on the 60,000 generated commands | Only by weakening the model, a law or the generator, which CODEOWNERS and review catch |
| 4. Behavior evidence | Broken rules (unit tests); broken laws (properties); changed behavior or error codes (contracts); lost or duplicated commands under concurrency (simulation); tests too weak to notice a mutated line (mutation testing); spec invariants nothing checks (spec-evidence) | Only by weakening tests or specs |
| 5. Agent harness | Destructive git, `uv publish`, reading `.env`, merging PRs, changing repo settings, editing the gate config or lockfile; asks before dependencies, specs, contracts, laws, `verification/`, `pyproject.toml`, tools or agent config change; lint after every edit; lint, types, tests, imports, tidy and spec-evidence before "done" | Only inside Claude Code; other agents rely on CI |
| 6. Human ownership | Behavior changes without the owner: specs and contracts need the owner's approval in the session and CODEOWNERS review on the PR | **Yes, until branch protection is on** (see [repository-setup.md](repository-setup.md)) |
| 7. Guidance | Steers agents to the right shape first | Yes: advisory |

## When each check runs

| Moment | What runs | Typical time (local) |
|---|---|---|
| Every edit (Claude Code hook) | `ruff format`, `ruff check` | well under a second |
| Agent tries to stop (hook) | Ruff, basedpyright, all tests, Import Linter, tidy, spec-evidence | about 4 s |
| End of a feature (developer or agent) | `uv run python -m tools.gate ci`: all gates | about 9 s warm, up to 14 s on a first run |
| Push or PR (CI) | `gate` (gitleaks, all gates, evidence file, simulation), `lean` with the Lean model (model, proofs, witnesses, axioms, scenarios and differential test against the model), then `evidence` (bundles every job's result) | under a minute each |
| After merge (CI) | `mutants` (changed files), `crosshair` and, with the Lean model, the spec mutants ([landing.md](landing.md#the-slow-lane)) | minutes, holds no merge |
| Merge | CODEOWNERS review on protected paths; required checks; merge queue | human |
| After merge (build it, see [trusted-merge.md](trusted-merge.md)) | random audits, deep verification queue, runtime monitors | async |

## Evidence strengths

Never collapse these into one "verified" badge. The merge policy decides which strength each kind
of change needs.

| Strength | Examples | What it establishes |
|---|---|---|
| Kernel-checked proof | The Lean model, opt-in ([deeper-verification.md](deeper-verification.md#the-formal-model-is-opt-in)) | A theorem about the model, checked by a small trusted kernel, under stated assumptions; nothing about the Python code |
| Differential test against a proved model | The oracle test in the `lean` job, with the Lean model | The Python core agrees with the proved model on every generated input |
| Solver-backed or bounded proof | Kani, Verus (Rust); Nagini (restricted Python, not wired) | Correctness for all inputs within the tool's model or bounds |
| Symbolic search | CrossHair | No counterexample on the paths explored in the time box; its own docs say this is not a proof |
| Executable contract | Contract scenarios | Agreement on the approved examples |
| Sampled evidence | Hypothesis properties and laws, the concurrency simulation | No counterexample found in the samples tried |
| Test-quality evidence | Mutation score | The tests notice deliberate breakage |
| Advisory | AI review comments | A second opinion; never a certificate |

Report every symbolic or proof outcome as one of `proved`, `bounded-only`, `searched-clean`,
`counterexample`, `timeout`, `unsupported` or `skipped`. A timeout is not a pass. Report every
proof result as "proved X about Y, trusting Z": for example, "proved `deposit_conserves` about the
Lean model, trusting Lean's kernel and the theorem statement", never "the example is proved". The
trusted base of each spec check is in
[`verification/TRUSTED-BASE.md`](../verification/TRUSTED-BASE.md).

## The evidence file

`uv run python -m tools.gate evidence` writes `target/evidence/evidence.json`
(`python-pr-evidence/v1-lite`, the same fields as the Rust template's `rust-pr-evidence/v1-lite`):
commit, tree, dirty flag, Python and uv versions, the `uv.lock` id, the git ids of `contracts/`,
`specs/`, `.importlinter`, `pyrightconfig.json`, `ruff.toml`, `uv.toml`, `pyproject.toml`,
`tools/`, `evals/`, `tests/laws.py`, `tests/conftest.py`, `verification/`, `.claude/`, `.github/`,
`_typos.toml`, `.python-version`, `AGENTS.md`, `CLAUDE.md`, `.mcp.json`, `.codex/`, `.gemini/`, `.cursor/`,
`.vscode/` and `renovate.json`, and every gate's result and time.

CI's last job, `evidence`, runs after every other job and writes `target/evidence/bundle.json`
(`python-pr-evidence-bundle/v1-lite`): the SHA-256, commit and result of the gate's file, and the
result of every job (`gate`, `crosshair`, and `lean` with the Lean model). It fails
unless the gate's file is for the same commit and passed, `gate` succeeded (and `lean`, wherever
the Lean model exists: `required_jobs` in `tools/evidence.py`), and no other job failed (`crosshair`
is advisory, and skipped on pull requests). CI also writes a CycloneDX SBOM of the locked
environment (`sbom.cdx.json`), uploads all three files and, on public repositories, signs the bundle
with GitHub artifact attestations: one for provenance, one carrying the SBOM. A merge controller checks these files
rather than trusting a green badge; see [trusted-merge.md](trusted-merge.md) for the full schema
they grow into.

What the files do not say:

- The bundle records each job's result, not what the job checked: mutant counts, CrossHair
  outcomes and Lean theorem names stay in the job logs.
- With the Lean model, the `gate` job builds no Lean oracle, so the three oracle tests skip there
  and its `test` gate still reads `passed`. A skipped test is not a pass: the `lean` job sets
  `LEDGER_LEAN_ORACLE`, which turns a missing oracle into a failure.

## Known gaps

| Gap | Where it is handled |
|---|---|
| Branch protection is not on by default | [repository-setup.md](repository-setup.md) |
| No merge controller or lanes yet | [trusted-merge.md](trusted-merge.md) |
| Hooks are Claude Code only | CI is the gate for every agent |
| Mutation is scoped per changed module, not per changed line; no coverage gate by design | [test-quality.md](test-quality.md) |
| No proof covers the Python code: the laws are sampled and searched; the opt-in Lean theorems are about the model, and the differential test ties Python to it on generated inputs only | [deeper-verification.md](deeper-verification.md): a Rust core via PyO3 for a proof about shipped code |
| The bundle records job results, not per-obligation outcomes (theorems, mutants) | Required CI checks ([repository-setup.md](repository-setup.md)); the full schema in [trusted-merge.md](trusted-merge.md) |
| Frozen dataclasses and Import Linter can be bypassed at runtime (`object.__setattr__`, `importlib`) | Review; Ruff and tidy flag the usual routes; treat a bypass as a trust-boundary change |
| Whether types and specs are well designed | Human review of spec changes ([spec-governance.md](spec-governance.md)) |

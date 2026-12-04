# The verification stack

Every guardrail in this template, strongest first. The rule behind it: when an agent repeats a
mistake, turn it into a check lower in this list rather than another sentence in `AGENTS.md`.

```
              ▲  weakest: the agent can ignore it
   7  Guidance          AGENTS.md · docs/ · decider-core skill · ADRs · example code
   6  Human ownership   specs/ + contracts/ (owner approves) · CODEOWNERS · PR relation declaration
   5  Agent harness     permissions (deny / ask) · hooks after every edit and before stopping
   4  Behavior evidence unit tests · properties · laws · contracts · simulation · mutation · spec-evidence
   3  Symbolic search   CrossHair over the laws (bug-finding, not proof)
   2  Lints + structure Ruff · Import Linter · tidy · pip-audit · typos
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
| 1. Types | `Any` written or inferred; impossible states (unions); unhandled variants (exhaustive `match`); ids mixed with amounts (`NewType`); ignored error branches (union returns); missing `@override` | Only by a suppression, which needs a reason and fails when unused; `# type: ignore` is switched off |
| 2. Lints and structure | Bare and broad `except`; security smells (`S`); complexity over 10, more than 5 arguments, 12 branches, 6 returns, 50 statements; missing public docstrings; `print`; relative imports; core imports of the shell, Pydantic or I/O, clock, randomness and network modules; files over 800 lines; suppressions without a reason; assertions that cannot fail; mocks in core tests; to-dos without an issue; commented-out code; change-history comments; undocumented constants; the guard config being removed; known-vulnerable dependencies; typos | Only by editing the gate config, which is owner-reviewed and denied to the agent |
| 3. Symbolic search | A law in `tests/laws.py` that fails for some input CrossHair can reach within its time box | Only by weakening the law, which CODEOWNERS and review catch |
| 4. Behavior evidence | Broken rules (unit tests); broken laws (properties); changed behavior or error codes (contracts); lost or duplicated commands under concurrency (simulation); tests too weak to notice a mutated line (mutation testing); spec invariants nothing checks (spec-evidence) | Only by weakening tests or specs |
| 5. Agent harness | Destructive git, `uv publish`, reading `.env`, merging PRs, changing repo settings, editing the gate config or lockfile; asks before dependencies, specs, contracts, `pyproject.toml`, tools or agent config change; lint after every edit; lint, types and tests before "done" | Only inside Claude Code; other agents rely on CI |
| 6. Human ownership | Behavior changes without the owner: specs and contracts need the owner's approval in the session and CODEOWNERS review on the PR | **Yes, until branch protection is on** (see [repository-setup.md](repository-setup.md)) |
| 7. Guidance | Steers agents to the right shape first | Yes: advisory |

## When each check runs

| Moment | What runs | Typical time (local) |
|---|---|---|
| Every edit (Claude Code hook) | `ruff format`, `ruff check` | well under a second |
| Agent tries to stop (hook) | Ruff, basedpyright, all tests | about 4 s |
| End of a feature (developer or agent) | `uv run python -m tools.gate ci`: all gates | about 4 s |
| Push or PR (CI) | `gate` (all gates + evidence file + simulation), `mutants` (PRs, changed files), `crosshair` (non-blocking) | about a minute each |
| Merge | CODEOWNERS review on protected paths; required checks; merge queue | human |
| After merge (build it, see [trusted-merge.md](trusted-merge.md)) | random audits, deep verification queue, runtime monitors | async |

## Evidence strengths

Never collapse these into one "verified" badge. The merge policy decides which strength each kind
of change needs.

| Strength | Examples | What it establishes |
|---|---|---|
| Kernel-checked proof | Lean (in the Rust template) | A theorem checked by a small trusted kernel, under stated assumptions |
| Solver-backed or bounded proof | Kani, Verus (Rust); Nagini (restricted Python, not wired) | Correctness for all inputs within the tool's model or bounds |
| Symbolic search | CrossHair | No counterexample on the paths explored in the time box; its own docs say this is not a proof |
| Executable contract | Contract scenarios | Agreement on the approved examples |
| Sampled evidence | Hypothesis properties and laws, the concurrency simulation | No counterexample found in the samples tried |
| Test-quality evidence | Mutation score | The tests notice deliberate breakage |
| Advisory | AI review comments | A second opinion; never a certificate |

Report every symbolic or proof outcome as one of `proved`, `bounded-only`, `searched-clean`,
`counterexample`, `timeout`, `unsupported` or `skipped`. A timeout is not a pass.

## The evidence file

`uv run python -m tools.gate evidence` writes `target/evidence/evidence.json`
(`python-pr-evidence/v1-lite`, the same fields as the Rust template's `rust-pr-evidence/v1-lite`):
commit, tree, dirty flag, Python and uv versions, the `uv.lock` id, the git ids of `contracts/`,
`specs/`, `.importlinter`, `pyrightconfig.json`, `ruff.toml`, `uv.toml`, `pyproject.toml` and
`tools/`, and every gate's result and time. CI uploads it and, on public repositories, signs it with
a GitHub artifact attestation. A merge controller checks this file rather than trusting a green
badge; see [trusted-merge.md](trusted-merge.md) for the full schema it grows into.

## Known gaps

| Gap | Where it is handled |
|---|---|
| Branch protection is not on by default | [repository-setup.md](repository-setup.md) |
| No merge controller or lanes yet | [trusted-merge.md](trusted-merge.md) |
| Hooks are Claude Code only | CI is the gate for every agent |
| Mutation is scoped per changed module, not per changed line; no coverage gate by design | [test-quality.md](test-quality.md) |
| Nothing here is a proof | [deeper-verification.md](deeper-verification.md): Rust core via PyO3, or a Lean oracle |
| Frozen dataclasses and Import Linter can be bypassed at runtime (`object.__setattr__`, `importlib`) | Review; Ruff and tidy flag the usual routes; treat a bypass as a trust-boundary change |
| Whether types and specs are well designed | Human review of spec changes ([spec-governance.md](spec-governance.md)) |

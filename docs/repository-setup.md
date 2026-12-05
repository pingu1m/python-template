# Repository setup

The settings below live in GitHub and in your accounts, not in files, so the template can't apply
them. Do them when you create a project. Until branch protection is on, the human-ownership layer is
advisory.

## Checklist for a new project

1. **Create from the template with Copier**, not GitHub's template button, so the project can
   receive template updates: `uvx copier==9.19.1 copy gh:pingu1m/python-template my-project`
   ([template-sync.md](template-sync.md)). It asks for `project_name` and `owner` and fills in the
   `CODEOWNERS` and README name lines.
2. **Set ownership:** `name` and `description` in `pyproject.toml`, and the owner in `specs/`.
3. **Replace the ledger** with your domain: follow [Starting a new project](#starting-a-new-project)
   below.
4. **Branch protection on `main`** (a ruleset):
   - Require a pull request before merging.
   - Require status checks: `gate` and `lean` (add `mutants` once PRs are flowing, and
     `store-integration` once its run time is known). Leave `crosshair`, `package` and `evidence`
     optional. The oracle tests skip in the `gate` job, so `lean` must
     be a required check of its own: a skipped oracle test is not a pass. The `evidence` job's
     `bundle.json` records every job's result, but nothing reads it before merge until a merge
     controller exists, so the required checks are what blocks a merge.
   - Require review from code owners.
   - Block force pushes and branch deletion.
   - Enable the **merge queue**; the CI workflow already runs on `merge_group`. Starting values
     (opinion; [ci-budget.md](ci-budget.md#merge-queue-and-revert-recommendations) has the
     arithmetic): build concurrency 10–20, merge group size 5–10, status-check timeout a little
     above the slowest required job's p95. Shrink groups when group failures rise.
   - **Plan note:** on a free personal account, rulesets and branch protection only work on
     **public** repositories. A private repository needs GitHub Pro, Team or an organization plan.
5. **Give agents their own identity:** a GitHub App or bot account for agent commits and PRs, with
   no admin rights and no merge rights. If agents push as the owner, "requires code-owner review"
   can't be enforced, because nobody can approve their own PR.
6. **Give the merge controller the only merge credential** (see [trusted-merge.md](trusted-merge.md)).
7. **Signed evidence:** GitHub artifact attestations work on public repositories or organization
   plans; on a private personal repository the CI steps skip and the files are uploaded unsigned.
   The `evidence` job signs the bundle's provenance and attests the SBOM against it: that is SLSA
   Build L2. L3 needs the build moved into a reusable workflow, which can wait until the template
   ships an artifact ([release.md](release.md)).
8. **Keep actions pinned to commit SHAs:** every `uses:` in `.github/workflows/` names a full
   commit SHA with its release in a trailing comment (`# v7.0.1`). A tag can be moved to other
   code; a SHA can't. Turn on the Actions policy "require actions to be pinned to a full-length
   commit SHA" (official). The three sibling templates pin the same release of each shared action;
   bump them together.
9. **Secrets:** turn on **secret scanning and push protection** (free on public repositories; a
   private one needs GitHub Secret Protection, $19 per active committer a month). Agents push as
   a GitHub App, so a push-protection block stops the agent; only the owner bypasses it, with a
   reason. Agents run without production credentials, with short-lived scoped tokens and egress
   limited to PyPI ([security.md](security.md)). Never put secrets in the repository.
10. **Install Renovate** on the repository; `renovate.json` holds the policy
    ([upgrade-cadence.md](upgrade-cadence.md)). Its PRs, and the action-digest PRs it opens, are
    lane D.
11. **Create the issue labels** the change-request form and triage use (a label that doesn't exist
    is not added): `needs-triage`, `needs-clarification`, `relation:equivalence`,
    `relation:same-contract`, `relation:bug-fix`, `relation:new-behavior`, `lane-d`, `dependencies`.
12. **Agent spend limits:** a per-member or per-bot spend limit and cost export
    ([agent-cost.md](agent-cost.md#guardrails)).
13. **Protect the `verified` branch** with a ruleset: block force pushes and deletion, and allow
    updates only from GitHub Actions, so only `verify-main.yml` moves it. Deploys read `verified`,
    never `main` ([release.md](release.md#the-watermark-last-fully-verified)).

## Starting a new project

Everything below encodes the example ledger. Replace each item or delete it; keep the shape.

| What | Where | What to do |
|---|---|---|
| The domain code | `src/ledger/` (`core/`, `shell/`, `http/`, `cli.py`, `replay_check.py`) | Write your deciders with the `decider-core` skill; keep the core pure |
| The tests | `tests/core/`, `tests/shell/`, `tests/http/`, `tests/test_cli.py`, `tests/test_replay_check.py`, `tests/strategies.py`, `tests/laws.py` | One property or law per invariant; keep the simulation and the store laws if your shell has concurrency |
| The store schema, corpus and API contract | `migrations/`, `contracts/events/ledger/`, `contracts/api/ledger.openapi.json` | Replace the ledger's migration and corpus with your own in the first commit, before anything is on `main` (after that, tidy keeps them append-only); regenerate the contract with `uv run python -m ledger.http.openapi --write contracts/api/ledger.openapi.json` |
| The spec | `specs/ledger.md` | Write `specs/<domain>.md` with an owner, a version and an invariant table |
| The contract scenarios | `contracts/ledger/basic.scenario`, run by `tests/core/test_contracts.py` | Write your own scenarios; they are shared with sibling repos only if the domain is |
| The Lean model and oracle | `verification/lean-model/`, `tests/core/test_lean_oracle.py`, the `lean` job in `.github/workflows/ci.yml` | Model your rules, or drop Lean (below) |
| The package name | `pyproject.toml` (`name`, `[project.scripts]`, `source_paths` under `[tool.mutmut]`), `ruff.toml` (`known-first-party`), `.importlinter` (`root_package` and module names), the `ledger.core` line in `REQUIRED_LINES` in `tools/tidy.py`, the codemap in `ARCHITECTURE.md` | Rename together in one PR |
| The `replay-matches` requirement | `REQUIRED_INVARIANT` in `tools/spec_evidence.py` | Keep it if your domain is event-sourced (the template requires it); give every spec a `replay-matches` row naming your replay property |
| The skill eval | `evals/decider-core/tasks.json` | Rewrite the three tasks for your domain |
| The owner | `.github/CODEOWNERS` and the spec header | Replace `@pingu1m` everywhere |

**If you don't keep the Lean model:** delete `verification/`, `tests/core/test_lean_oracle.py`,
the `lean` job in `.github/workflows/ci.yml` and `lean` in the `evidence` job's `needs` and
command, remove `lean` from `REQUIRED_JOBS` in `tools/evidence.py`, drop `lean` from the required
checks, and remove the `verification/` lines from `.github/CODEOWNERS`, `.claude/settings.json`,
`POLICY_PATHS` in `tools/evidence.py` and `AGENTS.md`. Then say in each spec that no proof covers
it. Rust's Kani and Aeneas jobs have no Python counterpart, so there is nothing else to drop.

## Local tools

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh     # uv 0.11.x (uv.toml rejects other minors)
uv sync --locked                                     # Python 3.14 and every dev tool, from uv.lock
uv sync --locked --group mutation --group symbolic   # optional locally: mutmut and CrossHair
```

Every tool (Ruff, basedpyright, pytest, Hypothesis, Import Linter, pip-audit, typos, mutmut,
CrossHair) is pinned to an exact version in `pyproject.toml`'s dependency groups and installed from
the lockfile, so local runs and CI use the same versions.

`uv run` syncs the environment exactly, so a plain `uv run` removes the `mutation` and `symbolic`
groups again and the next `uv run --group mutation` reinstalls them (a second or so). Always name
the group on the command that needs it, as the commands in this repository do.

## Python version and supply chain

- Bump `.python-version`, `requires-python` and `pythonVersion` in `pyrightconfig.json` on purpose,
  together, in their own PR.
- **Cooldown rule (the same in all three templates):** the package manager refuses any release
  younger than 3 days, because most malicious uploads are found and yanked within days. A project
  may set a longer window, never a shorter one; the window lives in package-manager config, never
  in a script.
- **Bot wait = package-manager floor.** The update bot's wait must equal the package manager's
  floor: a shorter wait opens PRs that fail to lock, and Renovate can't read uv's setting, so the
  two numbers match by hand. Here both are 7 days (`uv.toml` and the PyPI rule in
  `renovate.json`); actions wait 3. Security updates skip the bot's wait (official); if the floor
  blocks a security fix, exempt that one package with `exclude-newer-package` in a lane-D PR.
- `uv.toml` sets `exclude-newer = "7 days"`, longer than the 3-day floor: `uv lock` won't pick a
  release younger than a week. The lockfile records the window
  (`exclude-newer-span`), so `--locked` stays stable as time passes.
- **Licences:** the `licences` gate checks every installed package against one allow-list shared
  with the sibling templates (`ALLOWED_LICENCES` in `tools/gate.py`: MIT, Apache-2.0, Apache-2.0
  WITH LLVM-exception, BSD-2-Clause, BSD-3-Clause, ISC, Zlib, Unicode-3.0, 0BSD, PSF-2.0), with
  pip-licenses. Python licence metadata is messy, so the classifier spellings of those licences
  count too. Each exception is named with its reason in `LICENCE_EXCEPTIONS`, owner-approved.
- **SBOM:** the `evidence` job writes a CycloneDX 1.5 SBOM from the lockfile
  (`uv export --format cyclonedx1.5`, a uv preview feature) and attests it against the bundle.
  cyclonedx-py does not read `uv.lock`.
- `uv add` writes a lower bound at the newest release, which the cooldown then refuses. Add the
  package, lock, then pin the version the lock picked (`==` for tools, a range for runtime
  libraries).
- New dependencies are a human decision: an agent proposes the package, its PyPI link and why the
  standard library or existing dependencies don't do.
- pip-audit checks every package in the lock, in every group, on each gate run. Hashes in the lock
  prove identity, not safety; an advisory scan finds only known problems.
- Packages can run code at install time (sdists build locally). Run agents in a sandbox (container
  or VM) without host secrets.

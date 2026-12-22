# Repository setup

The settings below live in GitHub and in your accounts, not in files, so the template can't apply
them. Do them when you create a project. Until branch protection is on, the human-ownership layer is
advisory.

**A private repository on a free GitHub plan enforces none of the server-side rules below.**
Rulesets, branch protection, required checks, required code-owner review, the merge queue and a
protected `verified` branch all answer `HTTP 403 Upgrade to GitHub Pro or make this repository
public` there (seen on a test project made from the Rust sibling template). On such a repository
anyone with write access can merge a red PR, and `gh pr merge` needs no `--admin`; CODEOWNERS is
advisory. What still works: CI runs and reports, the agent's local permissions and hooks
(`.claude/`), and `verify-main`, which refuses to move `verified` past a red commit, so a deploy
that reads `verified` stays safe even when `main` goes red. The real options:

| Option | What you get |
|---|---|
| Make the repository public | Every rule below, free |
| A paid plan (GitHub Pro for a personal account, Team or Enterprise for an organization) | Every rule below on a private repository |
| Stay private and free | CI results are advisory: a bot or merge controller holds the only merge credential and merges only green PRs ([trusted-merge.md](trusted-merge.md#private-repositories-on-a-free-plan)); people agree not to merge red; `verify-main` is the alarm after merge |

## Checklist for a new project

1. **Create from the template with Copier**, not GitHub's template button, so the project can
   receive template updates. The one command, and why it uses the SSH URL and `--vcs-ref HEAD`,
   is in [template-sync.md](template-sync.md#creating-a-project). It asks for `project_name`,
   `owner` (no default: the template's author is never a project's owner) and `formal_model`
   (default no: whether to add the Lean model,
   [deeper-verification.md](deeper-verification.md#should-this-be-proved)), and fills in the
   `CODEOWNERS` lines, the project README and, with the Lean model, its files and CI job.
2. **Set ownership:** `name` and `description` in `pyproject.toml`, the opening paragraph of
   `AGENTS.md` (it describes the example domain), and the owner in `specs/`.
3. **Replace the example domain** with yours: follow [Starting a new project](#starting-a-new-project)
   below.
4. **Branch protection on `main`** (a ruleset):
   - Require a pull request before merging.
   - Require status checks: `gate`, and `lean` if the project has the Lean model (add
     `store-integration` once its run time is known; `mutants` runs after the merge, so it can't be
     required). Leave
     `crosshair`, `package` and `evidence` optional. The oracle tests skip in the `gate` job, so
     `lean` must be a required check of its own: a skipped oracle test is not a pass. The `evidence` job's
     `bundle.json` records every job's result, but nothing reads it before merge until a merge
     controller exists, so the required checks are what blocks a merge.
   - Require review from code owners.
   - Block force pushes and branch deletion.
   - Enable the **merge queue**; the CI workflow already runs on `merge_group`. Starting values
     (opinion; [ci-budget.md](ci-budget.md#merge-queue-and-revert-recommendations) has the
     arithmetic): build concurrency 10–20, merge group size 5–10, status-check timeout a little
     above the slowest required job's p95. Shrink groups when group failures rise.
   - **Plan note:** a private repository on a free plan refuses all of this; see the options at
     the top of this page.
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
    In one command (works on a free private repository):

    ```bash
    for label in needs-triage needs-clarification relation:equivalence relation:same-contract \
      relation:bug-fix relation:new-behavior lane-d dependencies; do gh label create "$label" --force; done
    ```
12. **Agent spend limits:** a per-member or per-bot spend limit and cost export
    ([agent-cost.md](agent-cost.md#guardrails)).
13. **Protect the `verified` branch** with a ruleset: block force pushes and deletion, and allow
    updates only from GitHub Actions, so only `verify-main.yml` moves it. Deploys read `verified`,
    never `main` ([release.md](release.md#the-watermark-last-fully-verified)).

**A solo project:** GitHub refuses `gh pr review --approve` on your own PR, so with one person
nobody can record an approval and "require review from code owners" can't be on. Until a second
person or an agent identity (step 5) exists, the owner's merge of a spec PR is the approval; say so
in the PR. The same holds in lane D (a migration, a stored-event change, a gate): write
`Human reviewer: solo owner: my merge is the review` and the "Why this is correct" paragraph yourself before merging,
naming the evidence you checked; the agent never drafts it. Steps 4, 9, 10 and 13 also need a
public repository or a paid plan; on a free private one they wait.

## Starting a new project

Everything below encodes the example domain (bank accounts). Do it as three PRs, in this order; each is green on
its own, so `verified` moves after each merge ([release.md](release.md#a-new-projects-first-merges)).

**1. Rename the package** (one PR, before anything else):

```bash
uv run python -m tools.rename_package booking   # your package name: lowercase, a Python identifier
uv lock                                         # owner-approved; confirms the renamed lock entry
uv run ruff format .                            # a longer name can push an import line over the limit
uv run python -m tools.gate ci
```

The tool replaces the package name in all three spellings (`ledger`, `Ledger`, `LEDGER`) in every
tracked file and moves every path that contains it: the package, tests, workflows, CODEOWNERS,
`.claude/settings.json`, the Dockerfile, environment variables, telemetry names, the spec, the
scenarios, the API contract, the event corpus, the Lean model (when the project has one) and the
docs. It leaves the
migrations alone (append-only; they don't name the package) and lists each example corpus file,
under its old and its new path, in `append-only-bootstrap.txt` under `.github/`: the owner's
allowance that lets tidy accept their deletion now and when the example domain goes (below). It refuses to run on a dirty working tree and prints any file that still names the old
package. The test-database variables (`TEST_DATABASE_URL`, `TEST_DATABASE_REQUIRED`) and the CI
Postgres user carry no package name, so nothing there needs renaming. Mutation testing skips
files that were only moved and re-tests the ones whose text changed; with the database set, as in
CI's `mutants` job (after a merge), the template's code has no surviving mutant.

**2. The spec PR:** add your spec as a new file, named after your domain, from
`specs/_template.md` with `**Status:** draft`, and your scenarios in `contracts/<domain>/`. A
draft's evidence that doesn't exist yet is reported as pending, so this PR is green before the
implementation exists ([spec-governance.md](spec-governance.md#the-spec-package)). The event
corpus (`contracts/events/<domain>/`) waits for step 3, with the code that writes it: replay-check
fails a draft spec that has one. Keep the
example spec (renamed to `specs/<package>.md`) and its scenarios until step 3: the example's tests
check against them. No two specs may cite the same test, so the new spec names its own. The example
holds `specs/<package>.md`, `contracts/<package>/` and `contracts/events/<package>/` until step 3,
so when your domain's name is the package name, give the new spec another name (the domain's noun,
such as `inventory` for package `stock`); the spec's file name is also its scenario and corpus
folder name.

**3. The implementation PR:** replace the example domain, write the evidence the spec names, and
set the spec to `approved`; from then on spec-evidence is strict, and the gate's `replay-check`
runs the scenarios in `contracts/<domain>/` (it fails when an approved spec has none) and every
version folder in `contracts/events/<domain>/`. Delete the example spec and
scenarios with the example code, in the same step that approves yours: while both specs cite the
same test, spec-evidence fails. This PR is new behavior in every module, so plan it at the frontier
or mid tier, not as one cheap plan ([plans/README.md](../plans/README.md#tier)). Replace each item below, or
delete it; keep the shape. When you delete an example file, tidy lists every doc that still names
it: backticked paths and globs in the Markdown under the top level, `docs/`, `.claude/skills/`,
`evals/`, `plans/`, `contracts/`, `specs/` and `verification/`, paths in their code blocks, and
`ops/slo.yaml`. Code and other config are caught by the tests and the gate; `git grep <old path>`
finds anything left.

| What | Where | What to do |
|---|---|---|
| The domain code | `src/<package>/` (`core/`, `shell/`, `http/`, `cli.py`, `replay_check.py`) | Write your deciders with the `decider-core` skill; keep the core pure |
| The tests | `tests/core/`, `tests/shell/`, `tests/http/`, `tests/test_cli.py`, `tests/test_replay_check.py`, `tests/strategies.py`, `tests/laws.py` | One property or law per invariant; keep the simulation and the store laws if your shell has concurrency; `tests/core/test_purity.py` keeps scanning your core |
| The store schema | `migrations/` | The template's `0001_events.sql` creates the generic `events` and `projection_checkpoints` tables and the example's `account_summaries`. Either keep it and add `<YYYYMMDDHHMM>_<yours>.sql`, named for the UTC minute (then name your checkpoint row in every query: `WHERE name = ...`), or delete it through the allowance below and write your own under a UTC-minute id (`<YYYYMMDDHHMM>_<yours>.sql`): a listed path may be deleted but never written again, so a new `0001_events.sql` fails tidy. Either way, no migration drops `account_summaries` here: squawk (CI's `store-integration` job, not `tools.gate`) bans `DROP TABLE`, so keep the unused table and retire it later ([persistence.md](persistence.md#retiring-a-table)) |
| The event corpus | `contracts/events/<package>/` | Delete the example corpus files (the rename put them in the allowance) and add your own in a new folder, with its own `expected-state.json`: your domain's name, or `v2` if the domain kept the package name, because a listed path may be deleted but never written again. Point `tests/shell/test_corpus.py` and `tests/test_replay_check.py` at it; the gate's `replay-check` finds every version folder itself |
| The HTTP layer and the API contract | `src/<package>/http/`, `tests/http/`, `contracts/api/<package>.openapi.json` | Change the routes and their tests together, then regenerate the contract in the same step with `uv run python -m <package>.http.openapi --write contracts/api/<package>.openapi.json` and commit it; the gate's `openapi` check fails on a stale one |
| The rejection codes | the code table in `docs/operations.md` | One row per error code; `tests/tools/test_error_codes.py` fails when the table and the core disagree |
| Telemetry and SLOs | instrument names in `src/<package>/shell/telemetry.py` and its tests, `ops/slo.yaml` | Keep the names and the SLO metrics in step |
| The spec table and the trusted base | `expected` in `tests/laws.py`, `verification/TRUSTED-BASE.md` | Transcribe your contract table into `expected` by hand; keep one trusted-base row per check. Without the Lean model the file has no Lean rows; rewrite the remaining rows (the laws, the scenarios, the corpus) for your domain's names |
| The Lean model and oracle (only with `formal_model`) | the `lean-model` folder, `spec-mutants.sh`, `check-axioms.sh` and the README in `verification/`, `test_lean_oracle.py` in `tests/core/`, the `lean` job in `.github/workflows/ci.yml` | Model your rules, or drop Lean (below). `spec-mutants.sh` mutates the example's code by exact text and stops at the first text it can't find, so rewrite its mutations with the model, at least one per branch of `decide` and `evolve`; write every constant and helper the spec states out literally in `contractTable`; rewrite the oracle test's generator, `render` and deliberately broken core; the verification README's "Rewriting the model" section says why and lists proof repairs. Update the theorem and file lists in the verification README, the Lean rows of the trusted base, and in `docs/deeper-verification.md` the Lean rows of "Running examples" and the section "What the Lean route claims, exactly", which describe your model (theorem count, mutant count, test names) |
| The contracts index | `contracts/README.md`, `contracts/events/README.md` | Name your scenarios and corpus folder; the gate's `replay-check` finds them from the spec's name, with no list to edit |
| The `replay-matches` requirement | `REQUIRED_INVARIANT` in `tools/spec_evidence.py` | Keep it if your domain is event-sourced (the template requires it); give every spec a `replay-matches` row naming your replay property |
| The skill eval | `evals/decider-core/tasks.json`, `tests/tools/test_skill_eval.py`, `.claude/skills/decider-core/SKILL.md` | Rewrite the three tasks, the test's example diff and the skill's worked example for your domain |
| The issue form | `.github/ISSUE_TEMPLATE/change-request.yml` | Its `area` example uses placeholders; add your domain's paths if you like |
| The owner | `.github/CODEOWNERS` (Copier fills it in) and the spec header | Use the same owner in both |
| Example words in prose | anywhere tidy doesn't look: `ARCHITECTURE.md`'s codemap, the `curl` lines in `docs/release.md`, endpoint names in `docs/persistence.md`, task ids in `evals/README.md` | Tidy lists stale paths, not bare file names or words. Before the implementation PR, run `git grep -n -i -e account -e deposit -e withdraw -e balance` and rewrite or delete each hit that describes your project. The template's manual (`docs/` pages such as functional-patterns, code-quality, deeper-verification, test-quality, verification-stack) uses the bank example to explain the template itself, and `copier update` keeps it in sync: leave those examples, and fix only the paths tidy lists. With the Lean model, deeper-verification's sections that describe the project's own model are the exception (the Lean row above) |

**Replacing the example corpus and migration once.** Tidy keeps `migrations/` and the corpus
files append-only against `origin/main`, and Copier puts the template's on `main` in the first
commit. So the owner lists the example paths to delete in `append-only-bootstrap.txt` under
`.github/` (one exact file path per line; no folders, so the project's own corpus files beside them stay
protected; the rename writes the corpus entries). Tidy then accepts deleting a listed file, never
editing one, and a path once listed can never be reused: a new file there counts as an edit, so new
files go under new names or folders. The file lives under `.github/`, so CODEOWNERS routes it to the
owner and agents can't edit it (`.claude/settings.json`). Delete it in the PR after the one that
deletes the example's files: tidy reads it from the working tree, so deleting it in the same PR
refuses those deletions.

**With or without the Lean model.** A project answers Copier's `formal_model` once; without it,
the Lean files, the oracle test and the `lean` job don't exist, the spec's
`decide-matches-spec` row cites only the law, and the evidence bundle doesn't require `lean`
(`required_jobs` in `tools/evidence.py` requires it only where the model's folder exists). To drop
the model later, delete those files and the `lean` job (with `lean` in the `evidence` job's
`needs`, environment and command), drop the Lean evidence from the spec row and the Lean rows from
the trusted base, and drop `lean` from the required checks. To add it later, see
[deeper-verification.md](deeper-verification.md#the-formal-model-is-opt-in). `verification/`
stays either way: it holds the trusted base.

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

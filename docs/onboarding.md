# Onboarding

**Status:** for a person joining a project built from this template. Agents start at `AGENTS.md`
instead.

In this repository agents write most of the code and machines check it. Your job is the part
machines can't do: approve what the code must mean (specs and contract scenarios), own the gates,
and read the evidence when something looks wrong.

## 1. Install the tools

| Tool | Why | Install |
|---|---|---|
| uv 0.11.x | Python 3.14, every dev tool and the lockfile; `uv.toml` rejects other minor versions | `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| git and the GitHub CLI (`gh`) | Branches, PRs, CI status | Your package manager |
| just and gitleaks 8.30.1 | `just hooks` installs the git hooks; the pre-commit hook scans staged changes with gitleaks (CI pins the same version) | Your package manager |
| elan (only with the Lean model) | Builds the Lean model, in projects made with Copier's `formal_model`; every rule change updates it. `uv sync` doesn't install it | The pinned installer in the `lean` job of `.github/workflows/ci.yml`; the README under `verification/` has the build commands |

Then, in a clone:

```bash
uv sync --locked                       # Python 3.14 and every pinned tool, from uv.lock
just hooks                             # the git hooks, once per clone (humans only; agents never)
uv run python -m tools.gate ci         # every gate: about 9 s warm, up to 14 s the first time
```

## 2. Run the gate

`uv run python -m tools.gate ci` runs Ruff, basedpyright, pytest, Import Linter, typos, tidy,
spec-evidence, spec-ears, zizmor (workflows), the licence allow-list and pip-audit, and stops at the first
failure. CI runs the same list (`GATES` in `tools/gate.py`) plus gitleaks and the `mutants` and
`crosshair` jobs (and `lean` where the project has the Lean model). The single checks:

```bash
uv run python -m tools.gate tidy            # size, comments, guard config, doc paths, invisible characters
uv run python -m tools.gate spec-evidence   # every invariant names evidence that exists
uv run python -m tools.gate spec-ears       # every requirement row is one EARS sentence
uv run --group mutation python -m tools.gate mutants origin/main
```

## 3. Approve a spec change

Only you change meaning. A PR marked **new behavior** edits `specs/` and `contracts/`; CODEOWNERS
routes it to you, and everything else in it is checked by machines. Review it like this:

1. Read the spec diff first, not the code: the contract table, the invariant rows and their
   `Evidence` column, the version bump.
2. Read the scenario diff in `contracts/`: each new line is an example a stranger could check by
   hand. Ask for one that exercises each new error code.
3. Check that each new invariant names a test or law that exists; the `spec-evidence` gate fails
   otherwise, so a green `gate` check means the names resolve, not that the tests are strong.
4. If a domain rule changed, check that `expected` in `tests/laws.py` (the spec table) changed
   with it, and, where the project has the Lean model, the model too with a green `lean` check.
5. Approve only the meaning. The code is approved by the required checks.

On a one-person repository GitHub won't let you approve your own PR (`gh pr review --approve`
fails), so your merge is the approval; say so in the PR
([repository-setup.md](repository-setup.md#checklist-for-a-new-project)).

[spec-governance.md](spec-governance.md) explains why the spec is the weak point and what a good
spec row looks like.

## 4. Read the evidence

Each CI run uploads two files (the `evidence` and `evidence-bundle` artifacts), signed with
artifact attestations on public repositories. Fetch one by name, `gh run download <run id> -n
evidence-bundle`: a plain `gh run download` also tries the image build's `*.dockerbuild` record and
fails with "zip: not a valid zip file".

`evidence.json` (`python-pr-evidence/v1-lite`), from the `gate` job:

| Field | What to check |
|---|---|
| `change.commit`, `change.tree`, `change.dirty` | The exact commit checked; `dirty` must be `false` |
| `environment` | Python and uv versions, the git id of `uv.lock` |
| `policy` | The git id of each human-owned path; a change you didn't expect means a policy file changed |
| `gates` | Each gate's `passed` or `failed` and its time |
| `result` | `passed` only when every gate passed |

`bundle.json` (`python-pr-evidence-bundle/v1-lite`), from the last job:

| Field | What to check |
|---|---|
| `gate_evidence` | The SHA-256, commit and result of `evidence.json`; the commit must equal `change.commit` |
| `jobs` | Each CI job's result: `success`, `failure`, `cancelled` or `skipped` (`mutants` runs on pull requests and pushes to `main`, not in the merge queue) |
| `problems`, `result` | Why the bundle fails, if it does; `gate` (and `lean`, with the Lean model) must be `success` |

What neither file proves: with the Lean model, the oracle tests skip inside the `gate` job (the
`lean` job runs them); CrossHair is advisory; and a passing record says the checks ran, not that the specs are right.
[verification-stack.md](verification-stack.md#the-evidence-file) has the details.

## 5. Find your way around

- The **lifecycle map** in [docs/README.md](README.md#lifecycle-map) lists every stage of a
  project's life, the page that covers it, and what the template doesn't cover yet.
- [ARCHITECTURE.md](../ARCHITECTURE.md) is the codemap.
- [repository-setup.md](repository-setup.md) lists the GitHub settings to configure and the
  files to change when you start a new project.
- [team.md](team.md#keeping-your-skills) says which judgments to keep doing
  yourself.

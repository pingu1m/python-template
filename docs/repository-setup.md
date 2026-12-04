# Repository setup

The settings below live in GitHub and in your accounts, not in files, so the template can't apply
them. Do them when you create a project. Until branch protection is on, the human-ownership layer is
advisory.

## Checklist for a new project

1. **Create from the template:** *Use this template → Create a new repository*.
2. **Set ownership:** `name` and `description` in `pyproject.toml`, the owner in
   `.github/CODEOWNERS` and `specs/`.
3. **Rename the package** if you like (`src/ledger` → `src/<yours>`): update `root_package` and
   the module names in `.importlinter`, the `[project.scripts]` entry, `source_paths` under
   `[tool.mutmut]`, the required lines in `tools/tidy.py`, and the codemap in `ARCHITECTURE.md`.
4. **Branch protection on `main`** (a ruleset):
   - Require a pull request before merging.
   - Require status checks: `gate` and `lean` (add `mutants` once PRs are flowing). Leave
     `crosshair` optional. `evidence.json` records only the `gate` job's gates, not Lean or
     mutation results, and the oracle tests skip in the `gate` job, so `lean` must be a required
     check of its own: a skipped oracle test is not a pass.
   - Require review from code owners.
   - Block force pushes and branch deletion.
   - Enable the **merge queue**; the CI workflow already runs on `merge_group`.
   - **Plan note:** on a free personal account, rulesets and branch protection only work on
     **public** repositories. A private repository needs GitHub Pro, Team or an organization plan.
5. **Give agents their own identity:** a GitHub App or bot account for agent commits and PRs, with
   no admin rights and no merge rights. If agents push as the owner, "requires code-owner review"
   can't be enforced, because nobody can approve their own PR.
6. **Give the merge controller the only merge credential** (see [trusted-merge.md](trusted-merge.md)).
7. **Signed evidence:** GitHub artifact attestations work on public repositories or organization
   plans; on a private personal repository the CI step skips and the evidence file is uploaded
   unsigned.
8. **Pin actions to commit SHAs** before relying on CI for anything sensitive; the template pins
   major version tags, and an exact tag for `astral-sh/setup-uv`, which stopped publishing major
   tags at v10.
9. **Secrets:** agents run without production credentials, with short-lived scoped tokens and
   egress limited to PyPI and GitHub. Never put secrets in the repository.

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
- `uv.toml` sets `exclude-newer = "7 days"`: `uv lock` won't pick a release younger than a week,
  which is when most malicious uploads get found and yanked. The lockfile records the window
  (`exclude-newer-span`), so `--locked` stays stable as time passes. In an emergency, override it
  for one package with `exclude-newer-package` in a reviewed PR.
- `uv add` writes a lower bound at the newest release, which the cooldown then refuses. Add the
  package, lock, then pin the version the lock picked (`==` for tools, a range for runtime
  libraries).
- New dependencies are a human decision: an agent proposes the package, its PyPI link and why the
  standard library or existing dependencies don't do.
- pip-audit checks every package in the lock, in every group, on each gate run. Hashes in the lock
  prove identity, not safety; an advisory scan finds only known problems.
- Packages can run code at install time (sdists build locally). Run agents in a sandbox (container
  or VM) without host secrets.

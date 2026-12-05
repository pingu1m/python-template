# Upgrade cadence

**Status:** the cooldown (`uv.toml`), the Renovate policy (`renovate.json`), the action pins and
`copier.yml` are in the template. Tagged template releases are not: the owner tags `v0.1.0` first
([template-sync.md](template-sync.md)).

| What | Rule | Why |
|---|---|---|
| Dependency cooldown | uv refuses PyPI releases younger than **7 days** (`uv.toml`) and Renovate waits the same 7 days for PyPI; actions wait 3. The floor across the three templates is 3 days; this one is stricter. Security updates skip the bot's wait | Every malicious release named in 2026 was pulled within about 3 hours (read once), and 8 of 10 attacks in one small sample had windows under a week (opinion, small sample); 3 days is the Dependabot and Renovate default (official). The bot's wait equals the floor ([repository-setup.md](repository-setup.md#python-version-and-supply-chain)) |
| Dependency PRs | One dependency per PR (no groups except actions). Patch updates of 1.0+ packages and uv lock-file maintenance may automerge after every required check (lane A); majors, and every tool that decides what the gate checks, never automerge (`renovate.json`) | Small bumps revert cleanly; a tool bump changes what is checked |
| Python | Adopt a new feature release (each October) once every dependency supports it, by the following March; drop a version when its bugfix window ends (2 years) | official: PEP 602 |
| uv | Bump the pinned minor (`uv.toml` `required-version`, `UV_VERSION` in CI) on purpose, in its own lane-D PR; uv's CycloneDX export is a preview feature that can change with it | The lockfile format follows uv's minor version |
| GitHub Actions | Pinned to commit SHAs; Renovate bumps them weekly as one group, never automerged; the same release in all three templates | A tag can move; a SHA can't |
| The template itself | Tag a release at least monthly (no tag yet; see below) | Big update PRs go stale (study, self-reported) |

## Keeping projects in step with the template

A repository created with GitHub's "Use this template" starts as one commit with unrelated history,
so it can never merge template updates (official). This template is a Copier template
(`copier.yml`): `copier update` regenerates the old and new template versions, re-applies the
project's own changes and writes conflicts inline (official). Each project runs the monthly update
in [template-sync.md](template-sync.md) and opens one update PR. Tagged releases are still to come. One team runs
about 190 repositories on one Copier template this way and found that update PRs that take real
work "just become stale", with pinned actions that the update bot also bumps as the larger conflict
source (study, self-reported): tag often, and let the template and Renovate share one preset.

Language-neutral pages (this one, `trusted-merge.md`, `delivery-metrics.md`, `security.md`,
`team.md`, ...) should have one source and a hash check in each gate; until then, change them in all
three templates in the same week.

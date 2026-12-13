# Release and deploy

**Status:** built: the container image (`Dockerfile`, the `package` CI job) and the watermark
(`.github/workflows/verify-main.yml` moves `verified`). **A deploy must use the `verified` branch,
never `main`.** **Not built, the next step in this order:** release versioning, a deploy target and
`deploy.yml`, canary and rollback, deploy events, previews. Feature flags are not built on purpose:
agents add one only when the owner asks, and the rules below apply from the first one. Merge on evidence, release
separately: that principle is in [trusted-merge.md](trusted-merge.md#after-merge).

## What the evidence says

- **Nobody releases each PR alone.** Facebook merged over 1,000 diffs a day and shipped through
  employees, then 2%, then 100%; Slack runs about 12 deploys a day through a 2% canary then
  10/25/50/75/100%; GitHub deploys merge-queue groups of 30 or more (study, self-reported).
- **Automatic rollback has the best evidence.** Slack cut customer-impact hours about 90% from the
  peak and credits automatic rollbacks for the big drop (study, self-reported, one company).
- **Deploying often, with automation, did not hurt quality** at Facebook and OANDA (study: ICSE
  2016, FSE 2016). There is **no controlled study** of change fail rate for decoupled against
  coupled deploy; treat this design as well-supported practice, not a measured effect.

## The release rule

| What | Rule |
|---|---|
| A service | Versioned by commit SHA, not SemVer. "Release" means "deploy a watermarked SHA". |
| A published library or CLI | SemVer through a release PR: `googleapis/release-please-action` (v4) with `release-type: python`, Conventional Commit PR titles, artifacts from `uv build --no-sources`, `uv publish` with PyPI trusted publishing (official). release-please does not publish by itself. |
| Release PR cadence | Let it accumulate and merge it daily or on demand, never per merged PR (opinion). |

`pyproject.toml` keeps `version = "0.1.0"` until the package is published.

## Packaging

The `Dockerfile` is multi-stage: uv installs the locked runtime dependencies (no dev tools) into a
virtual environment, and the final image is the same Python base, pinned by digest, running as a
non-root user with `uvicorn --factory ledger.http.app:app_from_environment` on port 8000. The
`package` CI job builds it with `docker/build-push-action`, `provenance: mode=max`, `sbom: true`
and `SOURCE_DATE_EPOCH` set to the commit time, exports it as an OCI archive with its provenance and
SBOM attached, and uploads that as the `image` artifact. Nothing secret goes in as a build
argument, because public provenance records build-argument values (official: Docker). The job
signs the archive with a GitHub artifact attestation where the repository already signs its
evidence (public repositories); verify with `gh attestation verify` before anything deploys. It
pushes to no registry: there is no deploy target yet. GitHub attestations alone are SLSA Build L2;
L3 needs a reusable workflow (official; cite SLSA v1.2, the current version).

Build and run it locally (the in-memory store unless you pass a database URL; `docker buildx
build` avoids the legacy-builder notice where buildx is installed):

```bash
docker build -t my-service .
docker run --rm -p 8000:8000 my-service                    # in-memory store
docker run --rm -p 8000:8000 -e LEDGER_DATABASE_URL=postgresql://user:password@host:5432/db my-service
curl -s localhost:8000/accounts/account-1
```

## The watermark: "last fully verified"

- `.github/workflows/verify-main.yml` runs on every push to `main`: the whole of `ci.yml` (gate,
  `crosshair`, `store-integration`, `package`, `mutants` over the source files the push changed,
  `lean` where the project has the Lean model, and the evidence bundle, called as a reusable workflow). The bundle records that
  `mutants` result, so the evidence for `main` shows the mutation run that gated `verified`.
- When every one of them succeeds, its last job fast-forwards the `verified` branch to that commit
  through the GitHub API (`force: false`, so it can only move forward). On a failure it doesn't
  move, descendants can't deploy, and the revert-first rule applies
  ([delivery-metrics.md](delivery-metrics.md#roll-back-first)). Protect `verified` so only that
  workflow can move it ([repository-setup.md](repository-setup.md)).
- A push with no earlier commit (a new project's first push) has nothing to diff, so its
  `mutants` run tests no file; the template's own CI tested that code.

### A new project's first merges

`verified` doesn't exist until the first green `verify-main` run creates it. In a project made
with Copier the expected path is:

1. The first push of the generated project: `verify-main` runs the template's code, which passes,
   and creates `verified` at that commit.
2. The rename PR (`tools/rename_package.py`): mutation testing re-tests the renamed files against
   the Postgres service; they pass as they did in the template, so `verified` moves.
3. The spec PR, with the spec at `Status: draft`: its missing evidence is pending, not failing,
   so `verified` moves.
4. The implementation PR: the spec turns `approved` with all its evidence, so `verified` moves.

If a merge in that sequence fails `verify-main`, `verified` stays at the last green commit, as for
any merge: fix forward with the next PR or revert. Never move `verified` by hand.

- Not built: `deploy.yml` on `workflow_run` of `verify-main` with `conclusion == success`, checking
  out the `verified` SHA, verifying the attestation, and deploying through a GitHub environment
  `production` restricted to `verified`, with prevent-self-review on (official: GitHub
  environments).

## Feature flags

**Default: no flags.** Agents add one only when the owner explicitly asks
([AGENTS.md](../AGENTS.md#write-code-like-this)); a small change that can be reverted comes
first. When the owner asks for one, these rules apply from the first flag.

Knight Capital reused an old flag name, deployed to 7 of 8 servers, and lost more than $460 million
in about 45 minutes (official: SEC order). Uber built a tool to delete about 2,000 stale flags
(study, self-reported). So flags get rules from the first one:

- **Typed input to the core:** the shell evaluates flags once per command through OpenFeature
  (`openfeature-sdk`; flagd with a JSON file, or the in-memory provider in tests) and passes an
  immutable `FlagSnapshot` into `decide`. The core never calls a flag SDK. Record the snapshot (or
  its hash) in event metadata so replay stays deterministic. Evaluation never throws and returns
  the default on error (official: OpenFeature spec), so the default is part of the spec.
- **Registry and check:** `flags/flags.json` lists each flag's `owner`, `type` (`release`, `ops`,
  `experiment`, `permission`), `default`, `created` and `expires`; a `flags` gate fails a release
  flag older than 14 days (Hodgson: "a week or two"; guideline), keeps removed names in a
  `retired` list that can never be reused, and caps active release flags at 20 (opinion).
- **Tests:** property tests run the decider with each flag on and off.
- **Lanes:** new behavior behind a default-off release flag may go through lane C. Turning a flag
  on in production is a release step gated by the canary, not a merge. Removing a fully-on flag is
  an equivalence change, shown by "core with the flag on ≡ core without the flag" over the
  property tests.

## Canary and rollback

- Reference: Argo Rollouts with an `AnalysisTemplate` on HTTP success rate; a failed background
  analysis aborts and sets the canary weight to zero (official). Steps 2% → 10 → 25 → 50 → 100.
- Compare the canary against a control, use at most about a dozen metrics starting from the SLIs,
  run one canary at a time (guideline: SRE Workbook).
- A failed canary rolls back automatically; agents never fix forward a failing canary.
- The cheap deploy target for a Python service is open: Argo Rollouts needs Kubernetes, and
  percent rollout on cheaper hosts was not verified.

## Deploy events

`deploy.yml` writes one JSON record per deploy: `deploy_id`, `service`, `env`, `sha`,
`started_at`, `finished_at`, `kind` (`planned` or `unplanned`), `rollback_of`, `flag_changes`, as a
GitHub deployment plus an uploaded artifact. This is the deployment stream
[delivery-metrics.md](delivery-metrics.md#collecting-them) needs for change fail rate and rework.

## Previews

Per-PR previews only for lanes C and D, not every PR: one shared preview cluster with a database
per PR, seeded from migrations and fixtures, torn down when the PR closes, agents on a read-only
token (vendor ⚠, Fly.io; opinion on the scope).

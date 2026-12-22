# Engineering manual

This folder is the single source of truth for how projects built from this template are developed,
verified and merged when most code is written by AI agents. It covers the repository itself and
everything around it: GitHub settings, CI, merge policy, deeper verification, agent tooling and
rollout.

Every page says what is **in the template today** and what you **build or configure** yourself.

## Read in this order

| Page | What it answers |
|---|---|
| [onboarding.md](onboarding.md) | For a person joining: tools, the gate, approving a spec change, reading the evidence |
| [verification-stack.md](verification-stack.md) | The guardrail pyramid: every check, what it stops, when it runs, how it is enforced |
| [functional-patterns.md](functional-patterns.md) | The eight functional techniques that make agent changes checkable, and what enforces each |
| [domain-modeling.md](domain-modeling.md) | How to model a new domain: text first, slices, types, the three kinds of error, the sandwich, where to stop |
| [code-quality.md](code-quality.md) | Naming, the Ruff rule groups and why, typing, errors, docstrings, comments, smells and agent smells |
| [trusted-merge.md](trusted-merge.md) | How most PRs merge on evidence and only a few reach a human: lanes, merge controller, evidence, audits, metrics |
| [spec-governance.md](spec-governance.md) | Humans own meaning: how specs are written, validated and reviewed, and why the spec is the weak point |
| [repository-setup.md](repository-setup.md) | The GitHub and identity settings a new project must configure (not possible from inside the repo) |
| [ci-budget.md](ci-budget.md) | Keeping verification fast and affordable at high PR volume |
| [delivery-metrics.md](delivery-metrics.md) | DORA's five metrics, whether fast merges stick, roll back first, measuring agent work |
| [test-quality.md](test-quality.md) | Telling strong tests from weak ones: mutation over coverage, the tidy test checks, Hypothesis settings, CrossHair limits, what studies say about LLM-written tests |
| [deeper-verification.md](deeper-verification.md) | Python's proof boundary, the running examples (simulation, CrossHair, mutation) and what building them taught us |
| [agent-setup.md](agent-setup.md) | Skills, MCP servers, hooks, parallel agents and model routing |
| [security.md](security.md) | The agent threat model, the Rule of Two, secrets and supply-chain controls |
| [agent-cost.md](agent-cost.md) | What an agent PR costs, the budgets, the caps and model routing |
| [team.md](team.md) | Roles, ownership, review capacity, on-call and keeping your skills |
| [landing.md](landing.md) | What it takes to land a change: the time budget, one full gate, the slow lane, review rounds, owner approval, test rules |
| [dev-flow.md](dev-flow.md) | The `just` commands every project shares: lint-fast, test (the stamp), test-slow, review, release, deploy with health check and automatic rollback, status, logs, rollback, host init; exit codes and the host profile |
| `docs/prototype-flow.md` (projects made with `delivery` prototype; here, the reference) | The prototype flow: no external CI, the author reviews their own change, the dev build and the deployed build each used once for real; when to leave it |
| [release.md](release.md) | Release and deploy: the container image and the verified watermark (built); versioning, flags, canary and rollback (not built) |
| [persistence.md](persistence.md) | The PostgreSQL event store, event versioning, the golden corpus, projections and migrations (built); backups (not built) |
| [operations.md](operations.md) | Telemetry, error codes, paging, runbooks, ops agents and the error-budget freeze |
| [slo.md](slo.md) · [postmortem-template.md](postmortem-template.md) | SLOs and burn-rate alerts; the postmortem form |
| [upgrade-cadence.md](upgrade-cadence.md) | How often dependencies, Python, uv, actions and the template move |
| [template-sync.md](template-sync.md) | Creating a project with Copier and the monthly `copier update` |
| [large-scale-change.md](large-scale-change.md) | Migrations across many files: ban rules, lanes, sharding, deprecation |
| [sources.md](sources.md) | The research behind all of this: key numbers, studies and links |
| [adr/](adr/) | Architecture decisions and the ADR template |
| [../plans/README.md](../plans/README.md) | Plan files for multi-module work |
| [../evals/README.md](../evals/README.md) | The `decider-core` skill eval and how to run it by hand |

## Lifecycle map

Every stage of a project's life, the page that covers it here, and how far the template goes.
**Covered**: documented and applied in the repository. **Documented only**: the docs describe it,
nothing runs it. **Not built yet**: neither; you build it. The three sibling templates carry the
same rows.

| # | Stage | Where | Status |
|---|---|---|---|
| 1a | Choosing a template | [README.md](../README.md#which-template) | Covered: which template, and one shared API contract (`contracts/api/ledger.openapi.json`) the frontend generates its types from |
| 1b | Bootstrapping (rename, remove ledger, keep guardrails) | [repository-setup.md](repository-setup.md#starting-a-new-project), [template-sync.md](template-sync.md), `decider-core` skill | Covered: `copier copy` fills in the name and owner and asks whether to add the Lean model (`formal_model`, default no), then a checklist; the template's `generated-project` CI job keeps a fresh project green with either answer; no tagged template release yet |
| 1c | Onboarding a human and an agent | [onboarding.md](onboarding.md), `AGENTS.md`, [team.md](team.md#keeping-your-skills) | Covered; no first-session agent prompt |
| 2a | Spec format and governance | [spec-governance.md](spec-governance.md), `specs/`, `specs/_template.md`, `contracts/`, `spec-interview` and `spec-review` skills | Covered: spec-evidence and spec-ears gates; the spec-adequacy gate is documented only; the spec skills have no eval |
| 2b | Request → spec → plan | [spec-governance.md](spec-governance.md#from-request-to-pr), `.github/ISSUE_TEMPLATE/`, [plans/README.md](../plans/README.md), `write-plan` skill | Covered: issue form, triage table, plan convention with a path check and plan tiers (a completeness check for cheap-tier plans) |
| 3a | ADRs | [adr/](adr/), `docs/adr/0000-template.md`, `AGENTS.md` (triggers) | Covered: template, triggers, CODEOWNERS; no ADR shape check |
| 3b | Domain modeling | [domain-modeling.md](domain-modeling.md), [functional-patterns.md](functional-patterns.md), `decider-core` skill, [ARCHITECTURE.md](../ARCHITECTURE.md#where-non-event-sourced-code-goes) | Covered |
| 3c | Event-sourcing evolution (versioning, upcasting, snapshots, projections) | [persistence.md](persistence.md#event-versioning-and-upcasters), [functional-patterns.md](functional-patterns.md#event-sourcing-pitfalls-reported-from-production) | Covered: `event_version`, a pure upcaster, an append-only golden corpus, a projection with its checkpoint; no snapshots (streams are short) |
| 4a | Agent rules, hooks, permissions, skills | `AGENTS.md`, [agent-setup.md](agent-setup.md), [../evals/README.md](../evals/README.md) | Covered; the skill eval runs by hand; `incident-rca`, `spec-interview`, `spec-review` and `write-plan` have no eval; one implementer subagent per tier in `.claude/agents/` |
| 4b | Parallel agents / worktrees | [agent-setup.md](agent-setup.md#parallel-agents) | Documented only: no overlap check |
| 4c | Context management | `AGENTS.md` (Context), [agent-cost.md](agent-cost.md) | Documented only; tidy keeps `AGENTS.md` under 200 lines |
| 5 | Testing and verification layers | [verification-stack.md](verification-stack.md), [test-quality.md](test-quality.md), [deeper-verification.md](deeper-verification.md) | Covered: laws, the spec-table law, contract scenarios, the simulation (also against PostgreSQL in `store-integration`) and mutation testing in every project; the Lean model is opt-in ([deeper-verification.md](deeper-verification.md#the-formal-model-is-opt-in)); no load tests |
| 6 | Review and merge (incl. trusted lanes) | [trusted-merge.md](trusted-merge.md) | Documented only: PR template, CODEOWNERS and signed evidence run; lanes, routing rules, merge controller and audits do not |
| 7 | CI and merge queue | [ci-budget.md](ci-budget.md), [repository-setup.md](repository-setup.md) | Covered |
| 8a | Dependencies and licences | [repository-setup.md](repository-setup.md#python-version-and-supply-chain), [upgrade-cadence.md](upgrade-cadence.md) | Covered: cooldown, lockfile, pip-audit, licence allow-list, `renovate.json` (the app is installed per repository) |
| 8b | SBOM, signing, provenance | [verification-stack.md](verification-stack.md#the-evidence-file), [release.md](release.md#packaging) | Covered: signed evidence (SLSA Build L2) and a signed CycloneDX SBOM per run |
| 8c | Secrets scanning | [security.md](security.md#the-controls), [repository-setup.md](repository-setup.md#checklist-for-a-new-project) | Covered: gitleaks in CI; push protection is a repository setting |
| 8d | Prompt injection / agent tool risk | [security.md](security.md) | Covered: threat model, lane-D agent config, invisible-character check, zizmor; the sandbox is set up per machine |
| 9 | Release and deploy | [release.md](release.md), [dev-flow.md](dev-flow.md) | Covered: `just release` and `just deploy` (a `vX.Y.Z` tag, per-host deploy, health check, automatic rollback), a non-root image with provenance and SBOM (`package`), the `verified` watermark (`verify-main.yml`); no flags or canary |
| 10 | Persistence and data | [persistence.md](persistence.md) | Covered: PostgreSQL store, append-only migrations linted by squawk, store laws in `store-integration`; backups and the restore drill are documented only |
| 11 | Observability and operations | [operations.md](operations.md), [slo.md](slo.md), [postmortem-template.md](postmortem-template.md), `incident-rca` skill | Covered: OpenTelemetry and JSON logs in the shell, the error-code test, `replay-check` in the gate, `ops/slo.yaml`; no alerts or scheduled replay check |
| 12a | CI time and compute cost | [ci-budget.md](ci-budget.md) | Covered |
| 12b | Runtime performance | `ops/slo.yaml` | Not built yet: a latency SLI placeholder; no benchmarks or measured threshold |
| 12c | Agent token cost | [agent-cost.md](agent-cost.md) | Documented only: nothing collects cost |
| 13 | Documentation upkeep | `tools/tidy.py`, `tests/tools/test_agent_settings.py`, `AGENTS.md` ("the code wins") | Covered: paths in docs and plans exist; no check that `AGENTS.md` commands match `ci.yml` |
| 14 | Delivery metrics and improvement loop | [delivery-metrics.md](delivery-metrics.md) | Documented only: nothing collects them |
| 15 | Maintenance and evolution | [upgrade-cadence.md](upgrade-cadence.md), [template-sync.md](template-sync.md), [large-scale-change.md](large-scale-change.md) | Covered: `copier.yml` and the update steps; no tag yet, no codemod folder or shared-docs check |
| 16 | Team and process | [team.md](team.md) | Documented only: one owner for every path |

## The idea in one paragraph

Agents now write far more changes than people can read. The answer is to change what needs a
human: people approve **meaning** (a small set of stable specs, contracts and trust boundaries), and
machines check **conformance** on every change (types, lints, properties, contracts, symbolic
search, mutation scores), with the result recorded as evidence bound to the exact commit. A change
that keeps the approved contracts can merge on that evidence; a change to the contracts, or one the
evidence can't cover, goes to a human or waits. How many PRs end up needing a person depends on how
many change meaning, which is the first thing to measure.

## Python's honest limit

No tool proves arbitrary Python. This template gives a strongly checked core (strict types, laws
sampled by Hypothesis and searched by CrossHair, contracts, mutation) inside a tested, validated
shell. Claim "a checked core inside a tested service", never "a verified Python service". Where a
rule needs a proof, put it in a Rust core or check it against a Lean model, which Copier adds on
request ([deeper-verification.md](deeper-verification.md#should-this-be-proved)).

## Keeping this manual current

This template repository is the canonical copy; its siblings `pingu1m/rust-template` and
`pingu1m/typescript-frontend-template` share the spec, the contract scenarios, the evidence idea
and most of this manual. A project
created from it gets a snapshot; when the template improves, compare and pull the relevant pages.
Record significant changes to the approach as ADRs here first.

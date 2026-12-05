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
| [code-quality.md](code-quality.md) | Naming, the Ruff rule groups and why, typing, errors, docstrings, comments, smells and agent smells |
| [trusted-merge.md](trusted-merge.md) | How most PRs merge on evidence and only a few reach a human: lanes, merge controller, evidence, audits, metrics |
| [spec-governance.md](spec-governance.md) | Humans own meaning: how specs are written, validated and reviewed, and why the spec is the weak point |
| [repository-setup.md](repository-setup.md) | The GitHub and identity settings a new project must configure (not possible from inside the repo) |
| [ci-budget.md](ci-budget.md) | Keeping verification fast and affordable at high PR volume |
| [delivery-metrics.md](delivery-metrics.md) | DORA's five metrics, whether fast merges stick, roll back first, measuring agent work |
| [test-quality.md](test-quality.md) | Telling strong tests from weak ones: mutation over coverage, the tidy test checks, Hypothesis settings, CrossHair limits, what studies say about LLM-written tests |
| [deeper-verification.md](deeper-verification.md) | Python's proof boundary, the running examples (simulation, CrossHair, mutation) and what building them taught us |
| [agent-setup.md](agent-setup.md) | Skills, MCP servers, hooks, parallel agents and model routing |
| [sources.md](sources.md) | The research behind all of this: key numbers, studies and links |
| [adr/](adr/) | Architecture decisions |
| [../evals/README.md](../evals/README.md) | The `decider-core` skill eval and how to run it by hand |

## Lifecycle map

Every stage of a project's life, the page that covers it here, and how far the template goes.
**Covered**: documented and applied in the repository. **Documented only**: the docs describe it,
nothing runs it. **Partly**: a few rules or a partial mechanism. **Not covered yet**: nothing; you
build it. The three sibling templates carry the same table.

| Stage | Where | Status |
|---|---|---|
| Choosing a template | [README.md](../README.md#which-template) | Partly: which template; no shared API schema between a backend and the frontend |
| Starting a new project from it | [repository-setup.md](repository-setup.md#starting-a-new-project), `decider-core` skill | Partly: a checklist; no script |
| Onboarding a person or an agent | [onboarding.md](onboarding.md), `AGENTS.md` | Partly: no first-session agent prompt |
| Spec format and governance | [spec-governance.md](spec-governance.md), `specs/`, `contracts/` | Covered; the spec-adequacy gate is documented only |
| Request to spec to plan | [agent-setup.md](agent-setup.md#planning-non-trivial-work) | Partly: no issue template or plan-file convention |
| Architecture decisions | [adr/](adr/) | Partly: one ADR, no template |
| Domain modeling | [functional-patterns.md](functional-patterns.md), `decider-core` skill | Covered |
| Event-sourcing evolution | [functional-patterns.md](functional-patterns.md#event-sourcing-pitfalls-reported-from-production) | Documented only: no event version field or upcaster example |
| Agent rules, hooks, permissions, skills | `AGENTS.md`, [agent-setup.md](agent-setup.md), [../evals/README.md](../evals/README.md) | Covered; the skill eval runs by hand |
| Parallel agents | [agent-setup.md](agent-setup.md#parallel-agents) | Documented only |
| Context management | [agent-setup.md](agent-setup.md) | Partly |
| Testing and verification | [verification-stack.md](verification-stack.md), [test-quality.md](test-quality.md), [deeper-verification.md](deeper-verification.md) | Covered; no tests against a real store, network or load |
| Review and merge | [trusted-merge.md](trusted-merge.md) | Partly: PR template, CODEOWNERS and signed evidence are applied; lanes, merge controller and audits are documented only |
| CI and merge queue | [ci-budget.md](ci-budget.md), [repository-setup.md](repository-setup.md) | Covered |
| Dependencies and licences | [repository-setup.md](repository-setup.md#python-version-and-supply-chain) | Partly: cooldown, lockfile and pip-audit; no licence policy, no update bot |
| SBOM, signing, provenance | [verification-stack.md](verification-stack.md#the-evidence-file) | Partly: signed evidence; no SBOM |
| Secrets scanning | [trusted-merge.md](trusted-merge.md) | Not covered yet: named, not set up |
| Prompt injection and agent tool risk | [repository-setup.md](repository-setup.md), [trusted-merge.md](trusted-merge.md) | Partly: no threat model |
| Release and deploy | [trusted-merge.md](trusted-merge.md#after-merge), [delivery-metrics.md](delivery-metrics.md) | Not covered yet: principles only, no versioning, packaging or deploy |
| Persistence and data | `src/ledger/shell/store.py` | Not covered yet: an in-memory store only |
| Observability and operations | [spec-governance.md](spec-governance.md#after-approval) | Not covered yet |
| CI time and compute cost | [ci-budget.md](ci-budget.md) | Covered |
| Runtime performance | none | Not covered yet |
| Agent token cost | none | Not covered yet |
| Documentation upkeep | `tools/tidy.py` (every doc path exists), `tests/tools/test_agent_settings.py` | Partly: no check that `AGENTS.md` commands match `ci.yml` |
| Delivery metrics | [delivery-metrics.md](delivery-metrics.md) | Documented only: nothing collects them |
| Maintenance and template updates | [Keeping this manual current](#keeping-this-manual-current) | Partly: no sync mechanism |
| Team roles | [repository-setup.md](repository-setup.md), [agent-setup.md](agent-setup.md#keeping-your-own-skills) | Partly: one owner for every path |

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
rule needs a proof, put it in a Rust core or check it against a Lean model
([deeper-verification.md](deeper-verification.md)).

## Keeping this manual current

This template repository is the canonical copy; its siblings `pingu1m/rust-template` and
`pingu1m/typescript-frontend-template` share the spec, the contract scenarios, the evidence idea
and most of this manual. A project
created from it gets a snapshot; when the template improves, compare and pull the relevant pages.
Record significant changes to the approach as ADRs here first.

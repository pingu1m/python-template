# Engineering manual

This folder is the single source of truth for how projects built from this template are developed,
verified and merged when most code is written by AI agents. It covers the repository itself and
everything around it: GitHub settings, CI, merge policy, deeper verification, agent tooling and
rollout.

Every page says what is **in the template today** and what you **build or configure** yourself.

## Read in this order

| Page | What it answers |
|---|---|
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

This template repository is the canonical copy; its Rust sibling is `pingu1m/rust-template`, which
shares the spec, the contract scenarios, the evidence format and most of this manual. A project
created from it gets a snapshot; when the template improves, compare and pull the relevant pages.
Record significant changes to the approach as ADRs here first.

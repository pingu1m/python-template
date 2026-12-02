# Sources

The research behind this template (late 2026). Numbers are as reported by their sources; most
industry figures are self-reported or observational, so treat them as directional.

## Why review must change

- **DORA 2025:** about 90% of developers use AI; adoption correlates with higher throughput but
  lower delivery stability. https://cloud.google.com/blog/products/ai-machine-learning/announcing-the-2025-dora-report
- **Faros AI 2026** (vendor, 22,000 developers): under high AI use, median review time +441%,
  incidents per PR +243%. https://www.faros.ai/blog/ai-code-quality-senior-engineer-review-burden
- **CMU/Stanford "2x mandate" study:** substantive human review fell from about 39% to 21% of PRs as
  volume tripled.
- **CR-Bench-v2** (Nov 2026): the best AI reviewers find about a third of known defects; AI review
  is not a certificate. https://arxiv.org/html/2611.02566

## Teams merging at volume

- **Meta RADAR:** 60.31% of eligible diffs auto-approved; reverts a third and incidents a fiftieth
  of other diffs (observational). https://arxiv.org/html/2605.30208
- **Lauren Tan, Grok Bot:** 10,926 merges in October 2026, about 0.5% reverted; "turn every
  correction into a deterministic check." https://ai.engineer/talks/O_zcc6Xl12g-all-code-is-slop-except-mine
- **OpenAI harness engineering:** human review optional on one internal codebase; architecture
  enforced by custom linters. https://openai.com/index/harness-engineering
- **StrongDM software factory:** no human code review; held-out scenarios and service twins.
  https://factory.strongdm.ai/
- **Claude Ship:** review, repair, approval and merge are separate roles. https://code.claude.com/docs/en/claude-ship
- **Stripe Minions:** 1,300+ agent PRs a week, all human-reviewed. https://stripe.dev/blog/minions-stripes-one-shot-end-to-end-coding-agents-part-2

## Specifications and proofs

- **Spec-Harness** (only 35.6% of verified LLM specs adequate): https://arxiv.org/html/2604.00280
- **CLEVER** (two certificates): https://arxiv.org/html/2505.13938v4
- **Cedar, verification-guided development** (Lean model + differential testing): https://arxiv.org/pdf/2407.01688 · https://aws.amazon.com/blogs/opensource/lean-into-verified-software-development
- **Proof-carrying code** (Necula): https://people.eecs.berkeley.edu/~necula/pcc.html
- **Certificate-Carrying Patch Promotion:** https://neurips.cc/virtual/2026/171439
- **The Rust sibling** of this template (Kani, Lean model, Aeneas): `pingu1m/rust-template`

## Architecture enforcement

Checked 2026-12-02 against each tool's own docs and release metadata.

- **Import Linter** 2.17 (2026-11-18): contract types forbidden, layers, independence, protected,
  acyclic_siblings, private_modules; unmatched `ignore_imports` is an error by default. https://import-linter.readthedocs.io/en/stable/release_notes/ · https://import-linter.readthedocs.io/en/stable/contract_types/
- **Grimp**: external packages, stdlib included, are squashed nodes; TYPE_CHECKING imports kept
  unless excluded. https://grimp.readthedocs.io/en/v3.16/_sources/usage.rst.txt
- **Tach** (now `tach-org/tach`, v0.35.3, 2026-10-06): ignores TYPE_CHECKING imports by default;
  dynamic string-path imports not supported. https://github.com/tach-org/tach
- **pytest-archon**: rules as pytest tests, transitive by default. https://github.com/jwbargsten/pytest-archon
- **PyTestArch** 5.1.1 (2026-11-08): rules as pytest assertions, no CLI. https://pypi.org/project/pytestarch
- The loophole table in `ARCHITECTURE.md` was produced by planting each import in the core and
  running `lint-imports`.

## Event sourcing

- **The decider** (Chassaing, 2021): decide, evolve, initial state, terminal; optimistic append
  with an expected version; snapshots as an optimisation for long streams. https://thinkbeforecoding.com/post/2021/12/17/functional-event-sourcing-decider
- **`eventsourcing` library**: projections with unique tracking records written atomically with
  the view; catch-up subscriptions; `class_version` and `upcast_vX_vY`. https://eventsourcing.readthedocs.io/en/stable/topics/projection.html · https://eventsourcing.readthedocs.io/en/stable/topics/domain.html
- **Overeem, Spoor, Jansen, Brinkkemper**, "An Empirical Characterization of Event Sourced Systems
  and Their Schema Evolution — Lessons from Industry", JSS 178 (2021): 19 systems, 25 engineers,
  five challenges. https://arxiv.org/abs/2104.01146

## Python verification

- **Nagini** (static verifier for a typed Python subset): https://pm.inf.ethz.ch/publications/EilersMueller18.pdf · https://github.com/marcoeilers/nagini
- **CrossHair limitations** ("not a guarantee"): https://crosshair.readthedocs.io/en/latest/limitations.html
- **deal** verifier (experimental, ~1% of code): https://deal.readthedocs.io/basic/verification.html
- **Hypothesis** (including stateful testing): https://hypothesis.readthedocs.io/
- **mutmut:** https://mutmut.readthedocs.io/ · **Cosmic Ray:** https://cosmic-ray.readthedocs.io/
- **Import Linter:** https://import-linter.readthedocs.io/en/stable/contract_types/
- **Pydantic strict mode** (coercion by default; strict JSON vs Python differ): https://docs.pydantic.dev/latest/concepts/strict_mode/
- **Typeguard** (`ALL_ITEMS`) and **beartype** (samples one item per level): https://typeguard.readthedocs.io/en/latest/api.html · https://beartype.readthedocs.io/en/latest/math
- **PyO3 / maturin:** https://pyo3.rs/ · https://www.maturin.rs/

## Python code quality and typing

- **PEP 8** and **PEP 257:** https://peps.python.org/pep-0008/ · https://peps.python.org/pep-0257/
- **Google Python Style Guide** (specific exceptions, no assert for validation, "about 40 lines"): https://google.github.io/styleguide/pyguide.html
- **Ruff** (explicit `lint.select`, rule groups, defaults): https://docs.astral.sh/ruff/linter/ · https://docs.astral.sh/ruff/settings/
- **basedpyright** (`recommended` mode, `reportAny`, `reportExplicitAny`): https://docs.basedpyright.com/latest/configuration/config-files/ · https://docs.basedpyright.com/latest/benefits-over-pyright/new-diagnostic-rules
- **ty 1.0** (vendor-reported speed, not defect-catching): https://astral.sh/blog/ty-1.0 · **Pyrefly:** https://pyrefly.org/en/docs/compare/
- **Dify's type-coverage ratchet** (46% coverage): https://pyrefly.org/blog/dify-pyrefly-coverage-ci
- **Agent PRs in Python repos** (89% smells, MSR '26): https://arxiv.org/pdf/2601.20109
- **AI commits at scale** (22.7% of issues survive): https://arxiv.org/abs/2603.28592
- **LLM Java smells** (+63%): https://arxiv.org/html/2510.03029v1 · **CodeSmellEval** (broad-except propensity): https://arxiv.org/pdf/2412.18989v1.pdf
- **Inaccurate LLM comments** (about one in five): https://arxiv.org/abs/2406.14836
- **Comment Traps** (commented-out code copied by assistants, FSE 2026): https://arxiv.org/abs/2512.20334
- **Ousterhout vs Martin on comments:** https://github.com/johnousterhout/aposd-vs-clean-code
- **Microsoft Pragmatic Rust Guidelines** (agent chapter: weasel words, tautological tests, end-state docs): https://microsoft.github.io/rust-guidelines/
- **Scott Wlaschin, Domain Modeling Made Functional;** Alexis King, "Parse, don't validate"; the decider pattern (Jérémie Chassaing).

## CI and supply chain

- **uv** (locking, `exclude-newer`): https://docs.astral.sh/uv/ · **pip-audit:** https://github.com/pypa/pip-audit
- **Predictive test selection** (Meta): https://dl.acm.org/doi/10.1109/ICSE-SEIP.2019.00018
- **SLSA, in-toto, Sigstore:** https://slsa.dev/ · https://github.com/in-toto/attestation · https://docs.sigstore.dev/
- **OPA PR checks:** https://www.openpolicyagent.org/docs/cicd/pr-checks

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

## Smells, detectors and thresholds

- **Ruff rule status** (stable vs preview, `PLR0917`, `ERA001` false positives): https://docs.astral.sh/ruff/rules/ · https://docs.astral.sh/ruff/rules/too-many-positional-arguments · https://docs.astral.sh/ruff/rules/commented-out-code/
- **Pylint `duplicate-code`** (pairs of different files only): https://pylint.readthedocs.io/en/latest/messages/refactor/duplicate-code.html · https://github.com/pylint-dev/pylint/blob/main/pylint/checkers/symilar.py
- **vulture** (confidence by kind, not measured precision): https://github.com/jendrikseipp/vulture · **jscpd:** https://github.com/kucherenko/jscpd
- **PyExamine** (MSR 2025; recall only, 94 snippets): https://arxiv.org/abs/2501.18327
- **Long Method on Python fragments** (≥ 67 lines: precision 1.00, recall 0.05; SBES 2026 preprint): https://homepages.dcc.ufmg.br/~figueiredo/publications/sbes2026preprint.pdf
- **Benchmark-derived thresholds** (Alves, Ypma, Visser, ICSM 2010; Java and C#, no defect data): https://doi.org/10.1109/ICSM.2010.5609747
- **Complexity vs size** (R² 0.40-0.44 over 24M methods and functions; Landman et al., JSEP 2015): https://homepages.cwi.nl/~jurgenv/papers/JSEP-2015.pdf
- **Size effects differ per project** (23 Java systems; Tahir et al., EMSE 2021): https://arxiv.org/abs/2106.04687

## CI and supply chain

- **uv** (locking, `exclude-newer`): https://docs.astral.sh/uv/ · **pip-audit:** https://github.com/pypa/pip-audit
- **Predictive test selection** (Meta): https://dl.acm.org/doi/10.1109/ICSE-SEIP.2019.00018
- **SLSA, in-toto, Sigstore:** https://slsa.dev/ · https://github.com/in-toto/attestation · https://docs.sigstore.dev/
- **OPA PR checks:** https://www.openpolicyagent.org/docs/cicd/pr-checks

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
- **PyO3 boundary behavior** (out-of-range int raises `OverflowError`; `PanicException` is a
  `BaseException`; free-threading default since 0.28): https://pyo3.rs/main/doc/src/pyo3/panic.rs ·
  https://docs.rs/crate/pyo3/0.29.1/source/guide/src/free-threading.md · https://github.com/pyo3/maturin-action
- **Cedar's verification-guided development** (Lean model, proofs about the model, differential
  random testing of the Rust code; ~185 s for proofs and models per change; daily 6 h fuzzing per
  target): https://arxiv.org/abs/2407.01688 · https://github.com/cedar-policy/cedar-spec ·
  https://aws.amazon.com/blogs/opensource/lean-into-verified-software-development

## Test quality

- **mutmut** (stats run and per-function test selection; no diff-against-base mode; pragmas and
  `do_not_mutate_patterns` for equivalent mutants): https://raw.githubusercontent.com/boxed/mutmut/master/README.rst
  · changelog (3.4.0 `mutate_only_covered_lines`, 3.5.0 `type_check_command`): https://data.safetycli.com/packages/pypi/mutmut/changelog?page=2
- **Cosmic Ray `cr-filter-git`** (skips mutations off lines changed against a branch): https://cosmic-ray.readthedocs.io/en/latest/how-tos/filters.html
- **Hypothesis settings and the built-in `ci` profile:** https://hypothesis.readthedocs.io/en/latest/reference/api.html
  · replaying failures and `GitHubArtifactDatabase`: https://hypothesis.readthedocs.io/en/latest/tutorial/replaying-failures.html
  · stateful testing: https://hypothesis.readthedocs.io/en/latest/stateful.html
- **Inozemtseva and Holmes, ICSE 2014:** coverage is not strongly correlated with suite
  effectiveness once size is controlled (31,000 suites, five Java systems). https://cs.ubc.ca/~rtholmes/papers/icse_2014_inozemtseva.pdf
- **Hora and Robbes, MSR 2026:** agents add mocks in 36% of test-changing commits against 26%. https://arxiv.org/abs/2602.00409
- **MockBench** (preprint, Oct 2026): agent mocks are executable but not more faithful. https://arxiv.org/pdf/2610.14629
- **LLM oracles follow the implementation** (GPT-3.5, 24 Java projects): https://arxiv.org/html/2410.21136v1
- **Test smells in LLM-written tests** (assertion roulette in 92.8–99%): https://arxiv.org/html/2410.10628v2
- **CrossHair limitations** and the **hypothesis-crosshair** backend: https://crosshair.readthedocs.io/en/latest/limitations.html
  · https://github.com/pschanely/hypothesis-crosshair · maintainer notes: https://gist.github.com/Zac-HD/28a81c7fc9c73637eba4b2f675bb3b5a

## Python code quality and typing

- **PEP 8** and **PEP 257:** https://peps.python.org/pep-0008/ · https://peps.python.org/pep-0257/
- **Google Python Style Guide** (specific exceptions, no assert for validation, "about 40 lines"): https://google.github.io/styleguide/pyguide.html
- **Ruff** (explicit `lint.select`, rule groups, defaults): https://docs.astral.sh/ruff/linter/ · https://docs.astral.sh/ruff/settings/
- **basedpyright** (`recommended` mode, `reportAny`, `reportExplicitAny`): https://docs.basedpyright.com/latest/configuration/config-files/ · https://docs.basedpyright.com/latest/benefits-over-pyright/new-diagnostic-rules
- **ty 1.0** (vendor-reported speed, not defect-catching): https://astral.sh/blog/ty-1.0 · **Pyrefly:** https://pyrefly.org/en/docs/compare/
- **Checker comparison** (Any bans, exhaustiveness, unannotated code): https://github.com/DetachHead/basedpyright/blob/main/docs/configuration.md · https://mypy.readthedocs.io/en/stable/error_code_list2.html · https://pyrefly.org/en/docs/migrate/mypy/strict-mode/ · https://docs.astral.sh/ty/reference/typing-faq · https://typing.python.org/en/latest/guides/unreachable.html
- **Typing-spec conformance** (Pyright 136/139, March 2026): https://pyrefly.org/blog/typing-conformance-comparison/ · **LSP latency:** https://github.com/microsoft/python-lsp-compare/blob/main/latest-results.md
- **ty's Pydantic support:** https://docs.astral.sh/ty/features/third-party/pydantic/
- **Legacy ratchet** (per-module strictness): https://mypy.readthedocs.io/en/stable/existing_code.html
- **Dify's type-coverage ratchet** (46% coverage): https://pyrefly.org/blog/dify-pyrefly-coverage-ci
- **Agent PRs in Python repos** (89% smells, MSR '26): https://arxiv.org/pdf/2601.20109
- **AI commits at scale** (22.7% of issues survive): https://arxiv.org/abs/2603.28592
- **LLM Java smells** (+63%): https://arxiv.org/html/2510.03029v1 · **CodeSmellEval** (broad-except propensity): https://arxiv.org/pdf/2412.18989v1.pdf
- **Agent refactoring PRs add Pylint issues** (24% of files, mostly convention-level): https://arxiv.org/abs/2605.21453 · **silent agent PRs** (30.6% raise the count): https://arxiv.org/html/2601.21102v1
- **Agent redundancy** (1.87× more similar to existing functions, one repository): https://arxiv.org/html/2601.21276v1
- **SlopCodeBench** (15 frontier agents erode 5–7× faster than human repos; anti-slop prompt): https://arxiv.org/html/2603.24755
- **Agent revert rates and nesting by vendor** (AIDev): https://arxiv.org/pdf/2609.17598
- **Lint and security feedback loops** (flagged samples to 11–13%): https://arxiv.org/abs/2508.14419
- **Located findings and feature deletion** (Claude Code, vendor-conflicted): https://arxiv.org/pdf/2611.29162
- **Context files** (followed, no significant success gain): https://arxiv.org/abs/2602.11988 · **rule sets for Claude Code** (random tied curated; negative constraints): https://arxiv.org/html/2604.11088
- **Error handling:** PEP 654 (`ExceptionGroup`, `except*`) https://peps.python.org/pep-0654/ · PEP 678 (`add_note`) https://peps.python.org/pep-0678/ · exhaustiveness with `assert_never` https://typing.python.org/en/latest/guides/unreachable.html · mypy `exhaustive-match` (off by default, not in `--strict`) https://github.com/python/mypy/issues/13597 · Ruff BLE001 exemptions https://docs.astral.sh/ruff/rules/blind-except/ · `returns` mypy plugin https://returns.readthedocs.io/en/latest/pages/contrib/mypy_plugins.html and `@safe` https://returns.readthedocs.io/en/0.25.0/pages/result.html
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

## Domain modeling and exhaustiveness

- **Exhaustiveness with `assert_never`** (typing council guide): https://typing.python.org/en/latest/guides/unreachable.html
- **NewType** (static only; arithmetic returns the base type): https://typing.python.org/en/latest/spec/aliases.html · https://docs.python.org/3/library/typing.html#newtype
- **dataclasses** (frozen is emulated; `replace` calls `__init__`): https://docs.python.org/3/library/dataclasses.html
- **mypy `exhaustive-match`** (opt-in): https://github.com/python/mypy/blob/master/docs/source/error_code_list2.rst · nested class patterns don't narrow: https://github.com/python/mypy/issues/19081
- **ty's match narrowing** (no exhaustiveness rule): https://github.com/astral-sh/ruff/pull/19508
- **PEP 705** (ReadOnly TypedDict), **PEP 767** (ReadOnly attributes, draft), **PEP 800** (disjoint bases, not sealing), **PEP 814** (frozendict, 3.15): https://peps.python.org/pep-0705/ · https://peps.python.org/pep-0767/ · https://peps.python.org/pep-0800/ · https://peps.python.org/pep-0814/
- **Pydantic conversion table** (lax coercions; what strict JSON still accepts): https://pydantic.dev/docs/validation/latest/concepts/conversion_table/
- **attrs, why not dataclasses:** https://www.attrs.org/en/stable/why.html

## CI and supply chain

- **uv** (locking, `exclude-newer`): https://docs.astral.sh/uv/ · **pip-audit:** https://github.com/pypa/pip-audit
- **Predictive test selection** (Meta): https://dl.acm.org/doi/10.1109/ICSE-SEIP.2019.00018
- **SLSA, in-toto, Sigstore:** https://slsa.dev/ · https://github.com/in-toto/attestation · https://docs.sigstore.dev/
- **OPA PR checks:** https://www.openpolicyagent.org/docs/cicd/pr-checks

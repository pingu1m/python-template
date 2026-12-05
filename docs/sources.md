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
- **Proof-carrying code** (Necula): https://people.eecs.berkeley.edu/~necula/pcc.html
- **Certificate-Carrying Patch Promotion:** https://neurips.cc/virtual/2026/171439
- **Why don't we write definitive formal proofs of bug-free code?** (Fabio Akita, 2026-10-24: the
  spec is the hard part, proofs hold for a model, proof size and brittleness, reward hacking, which
  incidents proofs would not have stopped): https://akitaonrails.com/en/2026/10/24/why-dont-we-write-definitive-formal-proofs-of-bug-free-code/
- **LLMs are making formal software verification feasible at a much larger scale** (Anthropic,
  2026-10-22: fuzz and round-trip tests turned into theorem statements; patches penalised against
  reward hacking): https://www.anthropic.com/research/formal-verification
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
- **Pydantic strict mode** (coercion by default; strict JSON vs Python differ): https://docs.pydantic.dev/latest/concepts/strict_mode/
- **Typeguard** (`ALL_ITEMS`) and **beartype** (samples one item per level): https://typeguard.readthedocs.io/en/latest/api.html · https://beartype.readthedocs.io/en/latest/math
- **PyO3 / maturin:** https://pyo3.rs/ · https://www.maturin.rs/
- **PyO3 boundary behavior** (out-of-range int raises `OverflowError`; `PanicException` is a
  `BaseException`; free-threading default since 0.28): https://pyo3.rs/main/doc/src/pyo3/panic.rs ·
  https://docs.rs/crate/pyo3/0.29.1/source/guide/src/free-threading.md · https://github.com/pyo3/maturin-action
- **Cedar's verification-guided development** (Lean model, proofs about the model, differential
  random testing of the Rust code; ~185 s for proofs and models per change; daily 6 h fuzzing per
  target; parser bugs missed because generators emit only valid input):
  https://arxiv.org/abs/2407.01688 · https://github.com/cedar-policy/cedar-spec ·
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
- **hypothesis-crosshair** backend (CrossHair's limitations are under Python verification): https://github.com/pschanely/hypothesis-crosshair · maintainer notes: https://gist.github.com/Zac-HD/28a81c7fc9c73637eba4b2f675bb3b5a

## Python code quality and typing

- **PEP 8** and **PEP 257:** https://peps.python.org/pep-0008/ · https://peps.python.org/pep-0257/
- **Google Python Style Guide** (specific exceptions, no assert for validation, "about 40 lines"): https://google.github.io/styleguide/pyguide.html
- **Ruff** (explicit `lint.select`, rule groups, defaults): https://docs.astral.sh/ruff/linter/ · https://docs.astral.sh/ruff/settings/
- **basedpyright** (`recommended` mode, `reportAny`, `reportExplicitAny`): https://docs.basedpyright.com/latest/configuration/config-files/ · https://docs.basedpyright.com/latest/benefits-over-pyright/new-diagnostic-rules
- **ty 1.0** (vendor-reported speed, not defect-catching): https://astral.sh/blog/ty-1.0 · **Pyrefly:** https://pyrefly.org/en/docs/compare/
- **Checker comparison** (Any bans, exhaustiveness, unannotated code): https://github.com/DetachHead/basedpyright/blob/main/docs/configuration.md · https://mypy.readthedocs.io/en/stable/error_code_list2.html · https://pyrefly.org/en/docs/migrate/mypy/strict-mode/ · https://docs.astral.sh/ty/reference/typing-faq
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
- **Context files** (followed, no significant success gain): https://arxiv.org/abs/2602.11988 · **rule sets for Claude Code** (rules beat none; no rule set significantly beat another; negative constraints): https://arxiv.org/html/2604.11088
- **Error handling:** PEP 654 (`ExceptionGroup`, `except*`) https://peps.python.org/pep-0654/ · PEP 678 (`add_note`) https://peps.python.org/pep-0678/ · Ruff BLE001 exemptions https://docs.astral.sh/ruff/rules/blind-except/ · `returns` mypy plugin https://returns.readthedocs.io/en/latest/pages/contrib/mypy_plugins.html and `@safe` https://returns.readthedocs.io/en/0.25.0/pages/result.html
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
- **mypy `exhaustive-match`** (opt-in, not in `--strict`): https://github.com/python/mypy/blob/master/docs/source/error_code_list2.rst · https://github.com/python/mypy/issues/13597 · nested class patterns don't narrow: https://github.com/python/mypy/issues/19081
- **ty's match narrowing** (no exhaustiveness rule): https://github.com/astral-sh/ruff/pull/19508
- **PEP 705** (ReadOnly TypedDict), **PEP 767** (ReadOnly attributes, draft), **PEP 800** (disjoint bases, not sealing), **PEP 814** (frozendict, 3.15): https://peps.python.org/pep-0705/ · https://peps.python.org/pep-0767/ · https://peps.python.org/pep-0800/ · https://peps.python.org/pep-0814/
- **Pydantic conversion table** (lax coercions; what strict JSON still accepts): https://pydantic.dev/docs/validation/latest/concepts/conversion_table/
- **attrs, why not dataclasses:** https://www.attrs.org/en/stable/why.html

## CI and supply chain

- **uv** (locking, `exclude-newer`): https://docs.astral.sh/uv/ · **pip-audit:** https://github.com/pypa/pip-audit
- **Predictive test selection** (Meta; 10-minute goal; under a third of tests, >99.9% of faulty
  changes caught): https://dl.acm.org/doi/10.1109/ICSE-SEIP.2019.00018 · https://engineering.fb.com/developer-tools/predictive-test-selection/
- **SLSA, in-toto, Sigstore:** https://slsa.dev/ · https://github.com/in-toto/attestation · https://docs.sigstore.dev/
- **OPA PR checks:** https://www.openpolicyagent.org/docs/cicd/pr-checks

## CI at high volume

- **DORA continuous integration** (commit-stage "upper limit of about 10 minutes"): https://dora.dev/capabilities/continuous-integration/
- **Fowler, Continuous Integration** (XP ten-minute build): https://martinfowler.com/articles/continuousIntegration.html
- **Jaspan and Green, build latency and predictability** (Google, IEEE Software 2023): https://research.google/pubs/developer-productivity-for-humans-part-4-build-latency-predictability-and-developer-productivity/ · summary (vendor): https://newsletter.getdx.com/p/build-times-and-developer-productivity
- **Google presubmit and post-submit:** https://research.google/pubs/pub45861/ · https://testing.googleblog.com/2018/09/efficacy-presubmit.html · regression test selection at a fixed budget: https://research.google/pubs/regression-test-selection-at-scale-2/
- **BMW pre- and post-submit CI:** https://arxiv.org/pdf/2501.11550
- **Anthropic, agentic coding straining CI** (25x jobs; vendor): https://claude.com/resources/articles/agentic-coding-is-straining-ci-heres-how-we-scaled-test-impact-analysis-at-anthropic
- **Caches:** Mercari Turborepo https://engineering.mercari.com/en/blog/entry/20260216-turborepo-remote-cache-accelerating-ci-to-move-fast/ · Sentry and Nx (vendor co-authors) https://blog.sentry.io/reduce-ci-time-with-nx-caching/ · Bazel remote caching https://bazel.build/remote/caching
- **Flaky tests:** Uber https://www.uber.com/blog/flaky-tests-overhaul/ · Slack https://slack.engineering/handling-flaky-tests-at-scale-auto-detection-suppression
- **Uber SubmitQueue** (serial queue collapse; speculation; builds per change): https://eng.uber.com/research/keeping-master-green-at-scale · https://arxiv.org/html/2501.03440v2 · https://www.uber.com/blog/slashing-ci-costs-at-uber/
- **Google flake-aware culprit finding and SafeRevert:** https://research.google/pubs/flake-aware-culprit-finding/ · https://research.google/pubs/saferevert-when-can-breaking-changes-be-automatically-reverted/
- **GitHub merge queue** (concurrency, merge limits): https://github.com/github/docs/blob/main/content/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue.md

## Delivery metrics

- **DORA metrics guide and history** (five metrics, rework rate added in 2024): https://dora.dev/guides/dora-metrics/ · https://dora.dev/guides/dora-metrics/history/
- **DORA 2024 and 2025 reports:** https://services.google.com/fh/files/misc/2024_final_dora_report.pdf · https://services.google.com/fh/files/misc/2025_state_of_ai_assisted_software_development.pdf · https://dora.dev/dora-report-2025/
- **DORA 2025 change-fail buckets** (secondary): https://rdel.substack.com/p/rdel-115-what-are-the-2025-benchmarks
- **Four Keys** (archived January 2024): https://github.com/dora-team/fourkeys · **Apache DevLake DORA:** https://devlake.apache.org/docs/DORA
- **Google, reliable releases and rollbacks:** https://cloud.google.com/blog/products/gcp/reliable-releases-and-rollbacks-cre-life-lessons/
- **Shopify release culture:** https://shopify.engineering/software-release-culture-shopify
- **Meta continuous deployment at scale** (OSDI '23): https://www.usenix.org/conference/osdi23/presentation/grubic
- **Kayenta** (automated canary analysis): https://cloud.google.com/blog/products/gcp/introducing-kayenta-an-open-automated-canary-analysis-tool-from-google-and-netflix
- **SRE Workbook error budget policy:** https://sre.google/workbook/error-budget-policy/
- **Agent PRs:** AIDev https://arxiv.org/html/2507.15003v1 · AIDev-pop https://arxiv.org/html/2601.15195 · matched Claude Code study (revisions before merge) https://arxiv.org/html/2509.14745v3
- **METR:** 2025 trial https://metr.org/blog/2025-07-10-early-2025-ai-experienced-os-dev-study/ · 2026 update https://metr.org/blog/2026-02-24-uplift-update/

## Skills, planning and review

- **Agent Skills donated to the Agentic AI Foundation:** https://www.anthropic.com/news/donating-agent-skills-to-the-agentic-ai-foundation
- **Vercel, AGENTS.md beat skills in its evals** (vendor): https://vercel.com/blog/agents-md-outperforms-skills-in-our-agent-evals
- **SkillsBench:** https://arxiv.org/abs/2602.12670 · **SWE-Skills-Bench:** https://arxiv.org/abs/2603.15401 · **AEVAL** (skill evals in CI): https://arxiv.org/pdf/2607.16345
- **Planning guidance:** Anthropic https://code.claude.com/docs/en/best-practices · OpenAI https://developers.openai.com/codex/learn/best-practices.md
- **Plans help coding agents** (ASE '26): https://arxiv.org/pdf/2608.06113 · https://arxiv.org/pdf/2604.12147 · **spec-driven development in practice:** https://arxiv.org/pdf/2608.25202
- **AI review acceptance:** CodeRabbit comments https://arxiv.org/abs/2607.03316 · bot suggestions vs human https://arxiv.org/html/2603.15911v1
- **SastBench** (LLM Semgrep triage): https://arxiv.org/html/2601.02941v1 · **review-effort prediction:** https://arxiv.org/html/2601.00753v2
- **Claude Code security-review action:** https://github.com/anthropics/claude-code-security-review
- **CI-Repair-Bench:** https://arxiv.org/pdf/2604.27148 · **Cloud-OpsBench:** https://arxiv.org/html/2603.00468 · **ITBench-AA:** https://huggingface.co/blog/ibm-research/itbench-aa
- **Google SRE, AI for reliable operations** (agent guardrails): https://sre.google/resources/practices-and-processes/ai-engineering-reliable-operations/

## Lifecycle

Research `lc-01` to `lc-08` and `rr-01` (Dec 2026), behind the pages in the
[lifecycle map](README.md#lifecycle-map). Links already listed above are not repeated.

### Security and supply chain

- **Meta, Agents Rule of Two:** https://ai.meta.com/blog/practical-ai-agent-security/ · **the
  lethal trifecta** (opinion): https://simonwillison.net/2025/Jun/16/the-lethal-trifecta/
- **OWASP agentic top 10, goal hijack:** https://genai.owasp.org/agentic-applications-2026/asi01-agent-goal-hijack/
- **"The Attacker Moves Second"** (adaptive attacks beat prompt-injection defences):
  https://arxiv.org/abs/2510.09023 · **hallucinated packages** (Spracklen et al., USENIX Security
  2025): https://arxiv.org/html/2406.10279v3
- **Agent incidents:** GitHub MCP issue leak https://invariantlabs.ai/blog/mcp-github-vulnerability ·
  `claude-code-action` security notes https://github.com/anthropics/claude-code-action/blob/main/docs/security.md
  · `run-gemini-cli` https://github.com/google-github-actions/run-gemini-cli/security/advisories/GHSA-wpqr-6v78-jr5g
  · Claude Code CVE-2025-59536 https://github.com/anthropics/claude-code/security/advisories/GHSA-4fgq-fpq9-mr3g
  and CVE-2026-39861 https://osv.dev/vulnerability/CVE-2026-39861 · Codex CLI (vendor ⚠)
  https://research.checkpoint.com/2025/openai-codex-cli-command-injection-vulnerability/ · Nx
  (vendor ⚠) https://snyk.io/blog/weaponizing-ai-coding-agents-for-malware-in-the-nx-malicious-package
  · Mini Shai-Hulud https://labs.cloudsecurityalliance.org/research/csa-research-note-mini-shai-hulud-ai-toolchain-supply-chain/
  · Rules File Backdoor (vendor ⚠) https://pillar.security/blog/new-vulnerability-in-github-copilot-and-cursor-how-hackers-can-weaponize-code-agents
  · secrets sprawl (vendor ⚠) https://blog.gitguardian.com/the-state-of-secrets-sprawl-2026/
- **Claude Code security and sandboxing:** https://code.claude.com/docs/en/security ·
  https://code.claude.com/docs/en/sandbox-environments · https://code.claude.com/docs/en/devcontainer
- **GITHUB_TOKEN and secure use of Actions:** https://docs.github.com/en/actions/concepts/security/github_token
  · https://docs.github.com/en/actions/reference/security/secure-use · zizmor audits
  https://docs.zizmor.sh/audits/
- **Secret scanning and push protection:**
  https://docs.github.com/en/code-security/secret-scanning/introduction/about-push-protection ·
  gitleaks releases https://github.com/gitleaks/gitleaks/releases
- **Cooldowns:** Renovate https://docs.renovatebot.com/key-concepts/minimum-release-age/ · Dependabot
  https://docs.github.com/en/code-security/dependabot/working-with-dependabot/dependabot-options-reference
  · https://nesbitt.io/2026/03/04/package-managers-need-to-cool-down
- **Licences and SBOM:** pip-licenses https://pypi.org/project/pip-licenses/ · `uv export`
  (CycloneDX) https://docs.astral.sh/uv/concepts/projects/export/ · cyclonedx-py
  https://cyclonedx-bom-tool.readthedocs.io/en/latest/usage.html
- **SLSA levels:** https://slsa.dev/spec/v1.0/levels · artifact attestations
  https://docs.github.com/en/actions/concepts/security/artifact-attestations

### Release and persistence

- **Feature toggles:** https://martinfowler.com/articles/feature-toggles.html · OpenFeature
  https://openfeature.dev/specification/ · Software Engineering at Google ch. 24
  https://abseil.io/resources/swe-book/html/ch24.html · Uber Piranha https://www.uber.com/blog/piranha/
  · Knight Capital SEC order https://www.sec.gov/litigation/admin/2013/34-70694.pdf
- **Canarying releases** (SRE Workbook): https://sre.google/workbook/canarying-releases/ ·
  **release engineering** (SRE Book): https://sre.google/sre-book/release-engineering/ · Argo
  Rollouts analysis https://argo-rollouts.readthedocs.io/en/stable/features/analysis/ · Slack
  deploy safety https://slack.engineering/deploy-safety/
- **Continuous deployment and quality** (ICSE 2016, FSE 2016):
  https://www.eecg.utoronto.ca/~stumm/Savor-ICSE16.html · https://www.eecg.utoronto.ca/~stumm/Rossi-FSE-16.html
- **Release tooling:** release-please https://github.com/googleapis/release-please · Docker build
  attestations https://docs.docker.com/build/ci/github-actions/attestations/ · GitHub environments
  https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments
  · per-PR preview environments (vendor ⚠) https://fly.io/learn/per-pr-preview-environments-for-coding-agents/
- **PostgreSQL event store:** sequences and gaps https://www.postgresql.org/docs/current/functions-sequence.html
  · `xid8` ordering https://event-driven.io/en/ordering_in_postgres_outbox/ · Emmett
  https://event-driven-io.github.io/emmett/event-stores/postgresql.html · Marten
  https://martendb.io/events/projections/async-daemon · https://github.com/JasperFx/marten/discussions/4953
- **Event versioning:** https://event-driven.io/en/simple_events_versioning_patterns/ · Young,
  weak schema https://leanpub.com/read/esversioning/leanpub-auto-weak-schema · crypto-shredding
  https://verraes.net/2019/05/eventsourcing-patterns-throw-away-the-key/
- **Migrations and backups:** Alembic https://alembic.sqlalchemy.org/en/latest/autogenerate.html ·
  Squawk https://squawkhq.com/docs/rules · expand and contract
  https://martinfowler.com/bliki/ParallelChange.html · continuous archiving
  https://www.postgresql.org/docs/current/continuous-archiving.html · pg_verifybackup
  https://www.postgresql.org/docs/current/app-pgverifybackup.html · pgBackRest https://pgbackrest.org/command.html
- **API contract:** OpenAPI breaking changes https://www.oasdiff.com/docs/breaking-changes ·
  openapi-typescript https://github.com/openapi-ts/openapi-typescript

### Operations

- **SRE Workbook:** implementing SLOs https://sre.google/workbook/implementing-slos/ · alerting on
  SLOs https://sre.google/workbook/alerting-on-slos/ · on-call https://sre.google/workbook/on-call/
- **SRE Book:** monitoring https://sre.google/sre-book/monitoring-distributed-systems/ · postmortem
  culture https://sre.google/sre-book/postmortem-culture/ · being on call
  https://sre.google/sre-book/being-on-call/
- **OpenTelemetry for Python:** https://opentelemetry.io/docs/languages/python/ · `error.type`
  https://opentelemetry.io/docs/specs/semconv/registry/attributes/error/ · OpenSLO
  https://github.com/OpenSLO/OpenSLO
- **Incident tools** (vendor ⚠): Datadog Bits AI SRE https://www.datadoghq.com/blog/building-bits-ai-sre/
  · incident.io https://docs.incident.io/investigations/measuring-accuracy

### Intake, specs and ADRs

- **Underspecified issues:** CLARITI https://arxiv.org/html/2604.14624 · Ambig-SWE
  https://arxiv.org/abs/2502.13069 · bug reports for agents https://arxiv.org/abs/2607.07593
- **Why agent PRs are merged or rejected:** https://arxiv.org/abs/2605.22534
- **Issue forms:** https://docs.github.com/en/communities/using-templates-to-encourage-useful-issues-and-pull-requests/syntax-for-issue-forms
- **ADRs:** Nygard https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions · MADR
  https://github.com/adr/madr · AWS process
  https://docs.aws.amazon.com/prescriptive-guidance/latest/architectural-decision-records/adr-process.html
- **Design docs at Google:** https://www.industrialempathy.com/posts/design-docs-at-google/

### Large-scale change and drift

- **Software Engineering at Google:** large-scale changes https://abseil.io/resources/swe-book/html/ch22.html
  · deprecation https://abseil.io/resources/swe-book/html/ch15.html
- **AI migrations at Google:** https://arxiv.org/abs/2501.06972 · **Airbnb test migration:**
  https://airbnb.tech/infrastructure/accelerating-large-scale-test-migration-with-llms/
- **Spotify fleet-wide refactoring:** https://engineering.atspotify.com/2023/05/fleet-management-at-spotify-part-3-fleet-wide-refactoring
- **Agent library migration study:** https://arxiv.org/html/2510.26699v3
- **Copier updates:** https://copier.readthedocs.io/en/stable/updating/ · GitHub template
  repositories https://docs.github.com/en/repositories/creating-and-managing-repositories/creating-a-repository-from-a-template
  · Kickstart Coding at Scale (PyCon DE 2026)
  https://pycon.de/archive/2026/talks/kickstart-coding-at-scale-how-project-template-automation-unlocks-developer-productivity/
- **Stale instruction files:** https://arxiv.org/abs/2610.30571 · https://arxiv.org/abs/2611.09802
- **Python release cadence** (PEP 602): https://peps.python.org/pep-0602/

### Agent cost and context

- **Claude Code costs and caps:** https://code.claude.com/docs/en/costs ·
  https://code.claude.com/docs/en/cli-reference · https://code.claude.com/docs/en/monitoring-usage
  · pricing https://platform.claude.com/docs/en/about-claude/pricing
- **Token use of agentic coding:** https://arxiv.org/abs/2604.22750 · failed trajectories
  https://arxiv.org/html/2511.00197v1 · tokens vs billed cost https://arxiv.org/abs/2607.12161 ·
  turn caps https://arxiv.org/html/2510.16786v1 · scout-then-route https://arxiv.org/abs/2608.04804
  · Aider architect mode (vendor ⚠) https://aider.chat/2024/09/26/architect.html
- **DORA on token volume:** https://dora.dev/insights/finding-balance-in-the-era-of-tokenmaxxing/
- **Context:** effective context engineering
  https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents · context rot
  https://www.trychroma.com/research/context-rot
- **Parallel agents:** AgenticFlict https://arxiv.org/abs/2604.03551 · co-active agent PRs
  https://arxiv.org/abs/2607.04697

### Team and skills

- **AI assistance and coding skills** (randomized trial):
  https://www.anthropic.com/research/AI-assistance-coding-skills
- **Automation bias:** https://pubmed.ncbi.nlm.nih.gov/21077562/ · Bainbridge, Ironies of
  automation https://gwern.net/doc/sociology/technology/1983-bainbridge.pdf · FAA SAFO 13002
  https://www.faa.gov/sites/faa.gov/files/other_visit/aviation_industry/airline_operators/airline_safety/SAFO13002.pdf
- **Code owners:** https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners
  · Microsoft, ownership and quality
  https://www.microsoft.com/en-us/research/publication/dont-touch-my-code-examining-the-effects-of-ownership-on-software-quality/
- **Review speed and size:** Software Engineering at Google ch. 9
  https://abseil.io/resources/swe-book/html/ch09.html · SmartBear (vendor ⚠)
  https://smartbear.com/learn/code-review/best-practices-for-peer-code-review/

### Risk routing

- **Meta diff risk, offline** (self-reported): https://arxiv.org/html/2410.06351v1 · the DRS
  blog https://engineering.fb.com/2025/08/06/developer-tools/diff-risk-score-drs-ai-risk-aware-software-development-meta/
- **Vercel, 58% of PRs merge without human review** (vendor ⚠):
  https://vercel.com/blog/58-percent-of-prs-in-our-largest-monorepo-merge-without-human-review
- **Bug prediction at Google:** https://research.google/pubs/does-bug-prediction-support-human-developers-findings-from-a-google-case-study/

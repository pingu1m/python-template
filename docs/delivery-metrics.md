# Delivery metrics

**Status:** a recommendation. The template emits no metrics; this page says what to measure once
a project built from it ships, and how to tell whether merging fast on evidence is working. Merge
and queue metrics (contract-preserving share, audits, CI minutes) live in
[trusted-merge.md](trusted-merge.md#metrics) and [ci-budget.md](ci-budget.md).

## DORA's five metrics

Official (dora.dev guides and the 2024 and 2025 DORA reports). DORA grew the original four keys
to five in 2024 and groups them in two factors:

| Factor | Metric | Definition |
|---|---|---|
| Throughput | Change lead time | Commit to version control until deployed in production |
| Throughput | Deployment frequency | How often a service deploys to production |
| Throughput | Failed deployment recovery time | Time to recover from a deployment that needed immediate intervention; external failures excluded |
| Instability | Change fail rate | Share of deployments that need immediate intervention, usually a rollback or hotfix |
| Instability | Deployment rework rate | "The ratio of deployments that are unplanned but happen as a result of an incident in production" |

- Rework rate was added in 2024 to test DORA's view that change fail rate stands in for rework.
  The definition says "incident"; the 2024 survey asked about unplanned deploys to fix "a
  user-facing bug". Decide which one you count and write it down.
- 2025 replaced the Elite/High/Medium/Low tiers with **seven team profiles** built on eight
  measures (throughput, instability, product and team performance, individual effectiveness,
  valuable work, friction, burnout) (study).
- AI is an **amplifier**: in 2025 AI adoption went with more throughput and still more
  instability; good systems got better, weak ones worse (study: a survey, correlation only;
  Google Cloud runs DORA and sells AI tools).
- Measure per service, use medians, never rank teams or agents, and never make a metric a target
  (guideline: DORA's guide).

## Do fast merges stick?

Watch four numbers weekly, per service:

| Metric | Counts |
|---|---|
| Change fail rate | DORA's definition above |
| Deployment rework rate | DORA's definition above |
| PR revert rate | Merged PRs later reverted ÷ merged PRs |
| Fix-forward rate | Merged PRs followed by a fix PR for them within N days ÷ merged PRs |

No verified source gives a ratio that proves less review is failing; the two published baselines
were refuted in the research. Watch the **trend**: if change fail rate or rework rate climbs while
throughput climbs, faster merging is not working. The only population benchmark is DORA 2025's
change-fail buckets: 8.5% of teams at 0–2%, the largest group (26%) at 8–16%, and 39.5% above 16%
(study, survey; percentages from a secondary source). Fix-forwards hide failures that reverts
would show, so count both.

## Roll back first

- **Roll back first, investigate second.** Google treats rollbacks as normal and advises against
  rushed cherry-picked roll-forward fixes (official: Google Cloud CRE). Shopify lets the author
  own recovery and choose either path, and its deploy tool stops a reverted commit from shipping
  alone (official: Shopify Engineering).
- Fix forward only when the author owns the change and the fix is small: one commit, through the
  full gate, in no more time than a revert would take.
- Safety nets that make speed tolerable:

| Net | What it does |
|---|---|
| Canary with automated judgment | Kayenta scores each metric and returns promote, marginal or roll back (official) |
| Staged rollout | Meta releases incrementally to limit blast radius (study: OSDI '23) |
| Evidence-gated auto-revert | Revert only when CI has enough evidence of the culprit (study: Google SafeRevert, ICST 2024) |
| Error budget | Over budget, freeze all changes except P0 and security fixes (guideline: SRE Workbook) |

## Agent-written work

The set below is synthesized from the evidence; no source prescribes it (study and vendor data,
dora-03):

| Area | Track |
|---|---|
| Throughput, always paired with stability | Merged PRs, next to change fail rate, recovery time, reverts and N-day follow-up fixes |
| Rework before merge | Revision commits after the first green CI; about 45% of merged Claude Code PRs needed some (study) |
| Review health | Time to first review, PR size p50/p90, share merged with no substantive review, abandonment |
| Codebase health | Duplication and churn |

- Judge at **organization level**, sliced by **agent and risk lane**; never score individuals.
- Don't trust self-reports: in METR's 2025 trial developers felt about 20% faster and were 19%
  slower (official: METR). METR calls its 2026 follow-up very weak evidence either way.
- The biggest hole: **nobody has published a post-merge revert or incident rate for agent-written
  code**. Your own numbers will be the first you have.

## Collecting them

- Three event streams: **changes** (commits or PRs), **deployments** (each with its commit SHAs
  and PR numbers, so squash merges don't break lead time) and **incidents** (each linked to the
  deployment that caused it). Rework rate needs one more field: a planned or unplanned flag on
  every deploy, set from the PR (for example a fix-forward label).
- In git and on GitHub, without asking the model to write anything: Claude Code's automatic
  `Co-Authored-By` trailer marks agent commits (count it case-insensitively,
  `git log --format='%(trailers:key=Co-Authored-By,valueonly)'`); `git revert`'s own text, "This
  reverts commit <sha>", marks reverts; PR labels set by the harness (agent, fix-forward) mark the
  rest. CI checks that the PR title, which becomes the squash commit's subject, is a Conventional
  Commits subject. No commit-msg hook: voluntary trailers undercount (the Linux kernel dropped
  `Assisted-by:` when about 10% of commits carried it).
- Google's Four Keys reference implementation was archived in January 2024; don't adopt it.
  Apache DevLake is maintained but does not compute rework rate (official: each project's docs).
- Start with the DORA Quick Check or a short script over the event log; don't build integrations
  before you start improving (guideline: DORA's guide).

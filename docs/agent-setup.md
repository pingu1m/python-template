# Agent setup

**Status:** `AGENTS.md`, `CLAUDE.md`, `.claude/settings.json` (permissions and hooks), the
`decider-core`, `incident-rca`, `spec-interview`, `spec-review` and `write-plan` skills and the
tier implementer subagents are in the template. The skills, MCP servers and parallel-agent setup below
are installed per machine.

## Instructions

- `AGENTS.md` is a short, hand-written index read by most agents (Codex, Cursor, Zed and others);
  `CLAUDE.md` only imports it. Never generate it with `/init`; delete stale lines.
- Prose rules decay in long sessions. Anything that must hold goes in a lint, hook or gate; when you
  rewrite a rule twice, mechanize it.

## Skills

`SKILL.md` (a folder with a `SKILL.md` file plus optional scripts and references) is the neutral
standard: Anthropic gave it to the Linux Foundation's Agentic AI Foundation, and Anthropic reports
more than 70 platforms support it (official, vendor-reported).

| Rule | Evidence |
|---|---|
| Rules that must always apply live in `AGENTS.md`, not in skills | In Vercel's evals an 8 KB docs index in `AGENTS.md` scored 100%, skills 53–79%; the agent never called the skill in 56% of cases (study, vendor blog, not replicated) |
| A few in-house skills, for long, occasional procedures | Curated skills gained only +4.5 points on software-engineering tasks (study: SkillsBench) |
| Name each skill in `AGENTS.md` ("when you do X, load skill Y") so it triggers | Explicit instructions lifted the skill from 53% to 79% in the same evals |
| Pin each skill (in the repository, or vendored at a recorded commit) and eval it before trusting it: a few real tasks with and without it, graded by a separate grader | Skill testing is immature; an agent that runs and grades a skill can quietly patch it (study: AEVAL preprint) |
| Don't bulk-install public skills | 92 of 98 public software-engineering skills had no significant effect, single skills ranged from +17.7 to −17.0 points (study: SWE-Skills-Bench); agent-written skills did worse than none (study: SkillsBench) |

This repository fits the policy: five skills in `.claude/skills/`. `decider-core`, versioned
with the code, named in `AGENTS.md` where it applies ("Adding business logic? Load the
`decider-core` skill"), for a long, occasional procedure: spec rows first, then types,
`decide`/`evolve`, properties, laws and scenarios. Its eval is a fixed set of three tasks with an
offline grader (`evals/decider-core/tasks.json`, `tools/skill_eval.py`); CI checks the task file
and the grader, and you run the agent by hand with and without the skill
([evals/README.md](../evals/README.md)). Candidates shared with the
Rust and TypeScript templates (`spec-package`, `property-tests`, `mutation-on-diff`,
`boundary-contracts`, `evidence-bundle`) should each be added only with an eval that shows a gain.

The other skills are named in `AGENTS.md` with their triggers too. `incident-rca` ("investigating
an alert or incident") has no eval yet, because there are no incidents to replay.
`spec-interview` ("turn an issue into a draft spec", adapted from an MIT skill with its upstream
commit recorded in the file) asks at most five questions on the issue and ends in a
`Status: draft` spec PR; `spec-review` ("review a spec PR") posts at most 10 correctness findings
as one comment, never a failing check; `write-plan` ("write the plan for this issue") writes
`plans/<issue>-<slug>.md` for the implementing tier. None of these has an eval yet; treat their
output as a draft. `.claude/agents/implement-cheap.md` (Haiku) and `implement-mid.md` (Sonnet)
implement a plan of their tier ([agent-cost.md](agent-cost.md#model-routing-default)).

Treat third-party skills as code that runs with your permissions: read them before installing,
record the upstream commit, and update by diffing.

### Planning non-trivial work

Anthropic and OpenAI document the same pattern (official), and controlled studies show plans help
coding agents by 5 to 15 points on SWE-bench Verified (study):

1. Clarify: ask until the task is unambiguous.
2. Write a plan or spec file that names real files, functions and tests in this repository.
3. Build in a fresh context, with the file as the definition of done.
4. Check the diff against the plan; report correctness gaps only, not style.

Scale the plan to the task: a bad plan does worse than none (study). Spec-driven-development
toolkits have only weak, self-reported evidence (study); none is needed here.

## MCP servers and language servers

- **basedpyright as the language server** (it ships `basedpyright-langserver`): hover types,
  references and diagnostics with the same rules the gate uses, instead of grepping.
- **Library docs for the exact versions in `uv.lock`** (a docs MCP server or Context7), which
  prevents stale-API mistakes; Pydantic and Hypothesis both changed APIs across major versions.
- Keep the list short: every server adds its tool descriptions to every turn.

## Hooks and permissions

The template's hooks format and lint after every edit and run Ruff, basedpyright, Import Linter,
tidy, spec-evidence and the tests before an agent may stop, whenever anything changed. Every
protected path has both an `Edit(...)` and a `Write(...)` entry. Permissions:

- **allow** the gate, the test, lint and type tools, `uv sync --locked`;
- **ask** before `uv add`, `uv remove`, `uv lock`, `uv pip`, commits, pushes, and edits to
  `specs/`, `contracts/`, `pyproject.toml`, `tools/`, `.claude/`, `verification/`, `evals/`,
  `tests/laws.py`, and the agent config and bot policy (`AGENTS.md`, `CLAUDE.md`, `.mcp.json`,
  `.codex/`, `.gemini/`, `.cursor/`, `.vscode/`, `renovate.json`);
- **deny** edits to `.github/`, `ruff.toml`, `pyrightconfig.json`, `.importlinter`, `uv.toml`,
  `uv.lock` and `.python-version`; destructive git and `git add -A` / `git add .`; `uv publish`;
  reading `.env`; merging PRs and
  changing repository settings.

Hooks only apply to Claude Code; for other agents, CI is the gate. The sandbox, token and
headless-run rules are in [security.md](security.md#the-controls).

## Keeping guides in sync

Before committing, run `/update-docs` for changes to OpenAPI contracts,
database migrations and storage code, telemetry,
`ops/slo.yaml`, `Dockerfile` or the dev-flow scripts (`scripts/dev/`, the justfile). The [skill](../.claude/skills/update-docs/SKILL.md)
explains how to check each guide. Adapt the path rules in
[`before-stop.sh`](../.claude/hooks/before-stop.sh) when moving files in a generated project.

The Claude Stop hook checks the current worktree against HEAD, including staged edits and
non-ignored new files. It names missing guides alongside fast gate failures and uses the same
retry limit. A changed guide still needs review for accuracy. This check sees all pending edits
in the checkout, including other people's edits, and cannot catch changes already committed.
It runs locally when Claude hooks are enabled. It does not install a Git hook or run in CI.

For example, a new SQL migration and a change to the service target in
`ops/slo.yaml` require updates to both [persistence.md](persistence.md) and [slo.md](slo.md).
Updating one guide clears only that reminder. Deleting a guide or changing only whitespace
does not satisfy the check.

## Parallel agents

- **Three to five agents per person**, one git worktree each (official: Claude Code's agent-teams
  docs; practitioners put one person's ceiling at three or four, opinion).
- Separate temporary directories, ports, data and virtual environments per worktree
  (`uv sync --locked` is fast with uv's shared cache).
- **No overlapping work.** Before starting, an agent lists the paths it will touch in its plan
  file; don't start when an open PR already changes them. 40.2% of repositories had co-active
  agent PR pairs, and replayed merges conflicted in 41.7% of different-agent pairs against 19.8%
  of same-agent pairs; about 23% of studied rejected agent PRs duplicated another open PR (study).
  A `claim-check` script that compares a plan's paths with open PRs' changed files is the cheap
  first step of the merge controller's "reject overlapping work" (not built).
- Send follow-up work in one area to the same agent or session family: same-agent pairs conflicted
  half as often (study).
- Fan out to several agents only for work that splits cleanly (independent modules, reviews),
  never for a sequential refactor: multi-agent results ranged from +81% to −70% against one agent,
  depending on whether the task decomposes (study).
- Serialize merges through the merge queue.

## Models

The routing default (plan strong, implement cheaper, explore on the cheapest) and the per-run caps
are in [agent-cost.md](agent-cost.md#model-routing-default). Re-run a small evaluation on your own
repository when models change; public leaderboards say little about your code.

## Keeping your own skills

The practice (hand-written core changes, explain-the-fix, drills) is in
[team.md](team.md#keeping-your-skills).

# Agent setup

**Status:** `AGENTS.md`, `CLAUDE.md`, `.claude/settings.json` (permissions and hooks) and the
`decider-core` skill are in the template. The skills, MCP servers and parallel-agent setup below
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

This repository fits the policy: one in-house skill, `decider-core` (`.claude/skills/`), versioned
with the code, named in `AGENTS.md` where it applies ("Adding business logic? Load the
`decider-core` skill"), for a long, occasional procedure: spec rows first, then types,
`decide`/`evolve`, properties, laws and scenarios. Its eval is a fixed set of three tasks with an
offline grader (`evals/decider-core/tasks.json`, `tools/skill_eval.py`); CI checks the task file
and the grader, and you run the agent by hand with and without the skill
([evals/README.md](../evals/README.md)). Candidates shared with the
Rust and TypeScript templates (`spec-package`, `property-tests`, `mutation-on-diff`,
`boundary-contracts`, `evidence-bundle`) should each be added only with an eval that shows a gain.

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
  `specs/`, `contracts/`, `pyproject.toml`, `tools/`, `.claude/`, `verification/`, `evals/` and
  `tests/laws.py`;
- **deny** edits to `.github/`, `ruff.toml`, `pyrightconfig.json`, `.importlinter`, `uv.toml`,
  `uv.lock` and `.python-version`; destructive git and `git add -A` / `git add .`; `uv publish`;
  reading `.env`; merging PRs and
  changing repository settings.

Hooks only apply to Claude Code; for other agents, CI is the gate.

## Parallel agents

- One git worktree per agent; separate temporary directories, ports and data per session.
- One virtual environment per worktree (`uv sync --locked` is fast with uv's shared cache).
- Don't run two agents on the same module at once; serialize merges through the merge queue.

## Models

Use the strongest model for planning, type and API design, specs and boundary review; a cheaper
model can fill in function bodies under the type checker and tests. Re-run a small evaluation on
your own repository when models change; public leaderboards say little about your code.

## Keeping your own skills

Hand-write the types and interfaces of new features, ask agents to explain each type error they
fixed, and review boundary, concurrency, dependency and spec changes yourself. Those are the
judgments the machines can't make for you.

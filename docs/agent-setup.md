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

Project skill (in this repository): `decider-core` scaffolds new business logic in the template's
shape: spec rows first, then types, `decide`/`evolve`, properties, laws and scenarios.

Skills worth building next, shared with the Rust and TypeScript templates: `spec-package` (write
specs and contracts, refuse silent weakening), `property-tests` (Hypothesis, stateful machines),
`mutation-on-diff`, `boundary-contracts` (schemas plus shared fixtures) and `evidence-bundle`.

Treat third-party skills as code that runs with your permissions: read them before installing,
record the upstream commit, and update by diffing.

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
  `specs/`, `contracts/`, `pyproject.toml`, `tools/`, `.claude/`, `verification/` and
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

# Template sync

**Status:** built: `copier.yml` makes this repository a Copier template, and the template's
`generated-project` CI job (a workflow Copier leaves out of projects) generates two projects, with
and without the Lean model, from each change to the files Copier reads and runs each project's own
gate. **Needs the owner:** tagged
releases (`v0.1.0` first); until a tag exists, create projects from `HEAD` (below) and
`copier update` has no release to move to.

GitHub's "Use this template" button gives a project one squashed commit with unrelated history, so
it can never merge later template changes (official: GitHub docs). Copier records the template
version a project was made from and, on update, regenerates the old and the new version and
re-applies the project's own changes, writing conflicts as `.rej` files or inline (official: Copier
docs).

## What is templated

Only files ending in `.jinja` (`_templates_suffix: ".jinja"`); everything else is copied as it is,
so this repository stays a runnable, gated project. Four questions:

| Question | Default | Used in |
|---|---|---|
| `project_name` | `python-template` | the README title (`README.md.jinja`) |
| `owner` | none (this repository answers `pingu1m`) | every line of *.github/CODEOWNERS.jinja* |
| `formal_model` | no (this repository answers yes) | whether the project gets the Lean model: the `_exclude` entries in `copier.yml`, the `lean` job in the CI twin, the Lean rows of the spec, the trusted-base table and the deeper-verification page ([why no](deeper-verification.md#the-formal-model-is-opt-in)) |
| `delivery` | `prototype` (this repository is gated) | how changes ship. `prototype` (the default, the dev-flow standard in [dev-flow.md](dev-flow.md)), for software that has not proven its value yet: no `.github/workflows/` and no pull-request form; `docs/prototype-flow.md`; the delivery parts of `AGENTS.md` and the project README say `just test` is the gate, the author reviews, `just release` ships and two real runs prove the change. `gated`: GitHub CI, pull requests and review before merge, as this repository does. Leave prototype with `copier update --data delivery=gated` once real users, money or a second person depend on it |

Each `.jinja` twin renders, with this repository's answers, to the plain file next to it (the plain
CODEOWNERS also ends with a template-only block the twin leaves out);
`tests/tools/test_template_files.py` fails when the two drift. Copier writes the rendered twin in
place of the plain file and leaves out `copier.yml`, so in a project made from the template that
test skips itself and the twins don't exist. The project README is its own short page, not a copy
of this repository's README (`tests/tools/test_template_files.py` checks it renders and names no
example file). Apart from the spec's Lean row, `specs/`, the package name and the names made from it
(environment variables, telemetry, the Lean model) are not templated, so the template stays a runnable project: rename
them in one command, `uv run python -m tools.rename_package <name>`, when you start
([repository-setup.md](repository-setup.md#starting-a-new-project)).

## Creating a project

```bash
uvx --from 'copier==9.19.1' copier copy --vcs-ref HEAD git@github.com:pingu1m/python-template.git my-project
```

Copier asks the four questions; answer them on the command line with `--data owner=you --data
formal_model=false` (or `=true` for the Lean model) and `--data delivery=gated` for CI and pull
requests instead of the prototype flow.

- **The SSH URL, not `gh:pingu1m/python-template`.** Copier expands `gh:` to an HTTPS URL, which
  fails for a private repository unless git has stored HTTPS credentials (`could not read
  Username`). The SSH URL uses your SSH key, like `git clone` does.
- **`--vcs-ref HEAD` until the owner tags a release.** No tag exists yet, so `--vcs-ref v0.1.0`
  fails; `HEAD` is the default branch's latest commit (without the flag Copier also falls back to
  it while there is no tag). Once `v0.1.0` exists, use `--vcs-ref v0.1.0`, or drop the flag to get
  the latest tag, so the project records a release `copier update` can move from.
- **Generate from the URL, never from a local clone.** `.copier-answers.yml` records the source
  as `_src_path`; a local path there means `copier update` can't find the template later.
- `uvx --from 'copier==9.19.1' copier` runs the pinned Copier on any uv version; older uv
  releases don't accept `uvx copier==9.19.1`.

Then commit the generated project as the first commit on `main`, with `.copier-answers.yml`; never
edit that file by hand (official: Copier docs). The project passes its own gate untouched: the
template's `generated-project` job checks exactly that, for both answers to `formal_model`. The next step is the rename and the bootstrap PR in [repository-setup.md](repository-setup.md#starting-a-new-project).

## The monthly update

Run this in each project once a month, by hand or from a scheduled workflow (not shipped; the
template has no scheduled jobs):

```bash
uvx --from 'copier==9.19.1' copier check-update   # exit code: is there a newer template tag?
git switch -c template-update
uvx --from 'copier==9.19.1' copier update --defaults --conflict rej
git status                              # resolve every *.rej file, then delete it
uv run python -m tools.gate ci
```

Open the result as one PR. It changes gates, CI or policy files, so it is lane D. Keep updates
small by tagging the template often: one team running about 190 repositories on one Copier template
found that update PRs needing real work go stale, with action pins also bumped by the update bot as
the largest conflict source (study, self-reported). If an update goes wrong, `copier recopy`
renders the template over the project again with the recorded answers, without the three-way
merge: a last resort that discards local edits to templated files.

## Needs the owner

- Tag `v0.1.0`, then tag after every merged change to shared docs, CI or gates.
- Decide whether projects get a scheduled update workflow from the template.

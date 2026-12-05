# Template sync

**Status:** built: `copier.yml` makes this repository a Copier template. **Needs the owner:** tagged
releases (`v0.1.0` first); until a tag exists, `copier update` has no release to move to.

GitHub's "Use this template" button gives a project one squashed commit with unrelated history, so
it can never merge later template changes (official: GitHub docs). Copier records the template
version a project was made from and, on update, regenerates the old and the new version and
re-applies the project's own changes, writing conflicts as `.rej` files or inline (official: Copier
docs).

## What is templated

Only files ending in `.jinja` (`_templates_suffix: ".jinja"`); everything else is copied as it is,
so this repository stays a runnable, gated project. Two questions:

| Question | Default | Used in |
|---|---|---|
| `project_name` | `python-template` | the README title (`README.md.jinja`) |
| `owner` | `pingu1m` | every line of *.github/CODEOWNERS.jinja* |

Each `.jinja` twin renders, with the defaults, to the plain file next to it;
`tests/tools/test_template_files.py` fails when the two drift. Copier writes the rendered twin in
place of the plain file and leaves out `copier.yml`, so in a project made from the template that
test skips itself and the twins don't exist. `specs/`, the package name and the
crate-style names are not templated: rename them by hand when you start
([repository-setup.md](repository-setup.md#starting-a-new-project)).

## Creating a project

```bash
uvx copier==9.19.1 copy --vcs-ref v0.1.0 gh:pingu1m/python-template my-project
```

Commit the generated `.copier-answers.yml`; never edit it by hand (official: Copier docs).

## The monthly update

Run this in each project once a month, by hand or from a scheduled workflow (not shipped; the
template has no scheduled jobs):

```bash
uvx copier==9.19.1 check-update        # exit code says whether a newer template tag exists
git switch -c template-update
uvx copier==9.19.1 update --defaults --conflict rej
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

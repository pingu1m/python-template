# <Issue number>: <short name>

<!-- Copy to plans/<issue>-<slug>.md for a task a cheap-tier model implements (plans/README.md).
     A frontier or mid model writes it and checks every fact first. `tidy` fails a `Tier: cheap`
     plan without Facts, Allowed files, Forbidden or Stop conditions, or a step without a Test first
     line and a Done when line that runs basedpyright or the gate. If a step needs more than about
     150 diff lines, or the plan has to carry whole files, the task is not cheap: write
     `Tier: mid` with that reason (plans/README.md, Tier). -->

Tier: cheap
Tier reason: <one line: why a cheap model can do this, e.g. one file, a failing test already shows the bug>

## Executor preamble (read first, follow exactly)

You are implementing this plan literally.

1. Do the steps in order. Before each step, write its test exactly as given. Change code until the
   step's Done when command prints the expected output, and paste that output.
2. Touch only the files under Allowed files.
3. If a step is wrong, ambiguous, contradicts another step, or is impossible, stop and check the
   Stop conditions. Never silently simplify, rename, reorder, merge or skip an instruction or a test.
4. Never weaken a test to make it pass.
5. Finish with the Completion report below. "All green" without it is not done.
6. The before-stop hook runs the whole cheap gate, so it can stay red until the last step; each
   step's own Done when command is what tells you the step is done.

## Goal

<One paragraph: what the user can do, or what is fixed, when this ships. Link the issue.>

## Spec ids

<The `specs/` rows this plan satisfies, like `R2` and `replay-matches` in the domain's spec, or
"none" for equivalence work.>

## Facts (verified <date>)

<Each a fact the planner checked by running it: a function's signature, a dataclass's fields, a
test name, a command's output. Mark anything unchecked UNVERIFIED; step 1 checks it first.>

## Creates

<Each file a step creates, one backticked path per bullet. `tidy` accepts these paths in this plan
before they exist; any other missing path fails. Write "none" if no step creates a file.>

## Deletes

<Each file a step deletes (`git rm <path>`), one backticked path per bullet, or "none". `tidy`
accepts these paths in this plan after they are gone.>

## Allowed files

<Every file a step may create, change or delete, in backticks. A file a command regenerates (the
OpenAPI document) is listed too, and committed. Anything else is a deviation.>

## Forbidden

- No new dependencies, because dependencies are owner-approved (`AGENTS.md`).
- No edits outside Allowed files.
- Never weaken, skip or delete a test, because a passing gate then proves nothing.
- No renames, because a rename widens the diff beyond what the steps check.

## Stop conditions

Stop, write what happened under Deviations, and hand back when:

- a fact above turns out wrong;
- a file a step names is missing;
- a test cannot be written as the step specifies;
- the gate is red twice in a row. Clearing a cache the docs name first (`rm -rf mutants`) and
  rerunning does not count as a red run.

## Steps

<Writing a Done when line: pytest already runs with `-q`, so don't add another (`-q -q` hides the
`N passed` line); `tidy` and `spec-evidence` print nothing on success, so end those commands with
`&& echo ok`; a step whose tests need Postgres puts the variable in the command
(`TEST_DATABASE_URL=postgresql://... uv run pytest ...`). A Change that edits existing text quotes
the old text byte for byte, copied from the file, in a ```text block. Put that block at column 0,
never inside a numbered or bulleted item: a block nested in a list item carries the item's
indentation, so the quote no longer matches the file.>

### Step 1: <short name>

**Test first** (<test file>, `test_<exact_name>`):

```python
# the exact assertions; the step is done when this passes
```

**Change:** <the exact function, dataclass or module to add or change. For fragile logic (parsing,
ids, retries, state transitions) give the code itself, with the reason in one clause.>

**Interfaces:** consumes <functions, dataclasses, events it calls or reads>; produces <functions,
events, dataclasses a later step uses>.

**Done when:** `uv run basedpyright` prints `0 errors, 0 warnings, 0 notes` and `uv run pytest <test file>` prints
`<N> passed`. pytest does not check types, so a step done on pytest alone leaves the next step a
red type check.

### Step 2: <short name>

**Test first** (<test file>, `test_<exact_name>`):

```python
```

**Change:** <...>

**Interfaces:** consumes <...>; produces <...>.

**Done when:** `TEST_DATABASE_URL=<url> uv run python -m tools.gate ci` ends with no failed gate,
and `rm -rf mutants && TEST_DATABASE_URL=<url> uv run python -m tools.gate mutants origin/main`
ends with no surviving mutant. A stale `mutants/` folder from an earlier run reports survivors CI
doesn't, and without the variable database code shows `no tests` (docs/test-quality.md).

## Review focus

<Up to five inputs the tests don't cover that are most likely to bite (the largest amount, an
empty history, a retry after a conflict, a closed account), so the reviewer knows where to look.>

## Deviations

<The implementer appends one entry per problem: step, problem, what was done instead, why.>

## Completion report

- Each step: status and its Done when output.
- Each deviation above.
- Each test weakened, skipped or not written.
- Anything believed still broken.

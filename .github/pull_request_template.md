## What and why

<!-- One or two sentences. Link the issue or spec. -->

Relation: <!-- equivalence | same contract | bug fix | new behavior -->
Plan: <!-- plans/<issue>-<slug>.md, or "none" for a change too small to need one -->
Tier: <!-- frontier | mid | cheap: the tier that implemented it (plans/README.md) -->
Launched by: <!-- the person who started the agent, plus agent and model -->
Human reviewer: <!-- someone other than the launcher; "none" only in lanes A–C; a solo owner in lane D writes "solo owner: my merge is the review" -->

## Relation to existing behavior (pick one)

- [ ] **equivalence**: refactor only; behavior must not change
  - Which test or property pins the behavior:
  - Code changed to make a proof or check pass? Which inputs behave differently?
- [ ] **same contract**: new implementation, unchanged spec; properties, laws and contracts still pass
- [ ] **bug fix**: unchanged outside the defect; a failing test was added first
- [ ] **new behavior**: changes `specs/` and `contracts/` (owner review required)

## Evidence

<!-- These boxes are the author's own claims, not evidence. The CI results are the evidence. -->

- [ ] `uv run python -m tools.gate ci` passes locally
- [ ] New or changed invariants have a property or law, named in the spec's Evidence column
- [ ] No gate, property, law or contract was weakened
- [ ] I reread the diff for removed behavior after the gate turned green

## Why this is correct (lane D only)

<!-- A person writes this paragraph; the agent may answer questions but never drafts it. A solo
owner writes it too, before merging: which evidence convinced you (the scenarios, the replayed
corpus, the migration run) and which input you checked by hand. -->

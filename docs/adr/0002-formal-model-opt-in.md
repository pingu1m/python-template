# ADR 0002: The Lean model is opt-in for projects

- **Status:** proposed (the owner decided this in chat on 2026-12-05; the owner sets accepted)
- **Date:** 2026-12-05
- **Deciders:** the owner (CODEOWNERS)
- **Enforced by:** `copier.yml` (`formal_model`, default no, and its `_exclude` entries);
  `tests/tools/test_template_files.py`; the template's `generated-project` workflow, which makes a
  project with each answer and runs its gate

## Context

ADR 0001 item 6 put a differential test against a proved Lean model into every project. Running
the template's examples and test drives on new domains, in this template and its Rust sibling,
gave this record (study, our runs):

- Kani caught one real code bug cheaply in Rust (a withdrawal of the full balance refused) that the
  property tests missed. The Lean model caught no code bug.
- The Lean model's value was exposing that our theorems were weaker than the spec: 10 of 16 spec
  mutants survived until the spec-table theorem `decide_matches_the_spec` was added.
- The one real spec bug (concurrent clients losing commands) came from the simulation test.
- Every test drive on a new domain paid to rewrite the Lean model, its theorems and its spec
  mutants; the Rust drive also had to drop Aeneas.
- AWS Cedar saw the same ratio: proofs found 4 bugs, differential and property tests 21 (study).

Fabio Akita's review of the limits of formal proofs
([sources](../sources.md#specifications-and-proofs)) says proof pays where the spec is objective,
slow-changing and costly to get wrong, and not for business rules that change within months.

## Decision

We will make the Lean model opt-in. Copier asks `formal_model` (default no). With yes, a project
gets today's behaviour: the model, its theorems, witnesses, spec mutants and axiom check, the oracle
test, the `lean` CI job as a required check, and the Lean evidence in the spec and the trusted base.
With no, none of those files or jobs exist and the spec cites no Lean evidence.

Every project keeps what we learned about proving the right thing: the spec-table law
`decide_matches_the_spec` (Hypothesis in the gate, CrossHair in CI), the other laws, the contract
scenarios, the concurrency simulation, mutation testing, `verification/TRUSTED-BASE.md` trimmed to
the checks the project has, owner-approved reference rules and the reward-hacking rule. This
template keeps the Lean model and its CI job: it is the worked example, and its own answers say yes.

## Alternatives considered

- **Keep the model in every project.** Each new domain pays the rewrite for evidence that, so far,
  found no code bug.
- **Remove it from the template too.** Loses the worked example for the domains where proof does
  pay, and the template's own check that the model, the scenarios and the Python core agree.
- **Ship it disabled.** A disabled proof rots and still costs review; ADR-level removal or a real
  opt-in is cleaner.

## Consequences

- A default project has one toolchain fewer (no elan) and no Lean upkeep on each rule change.
- Its spec rules are sampled and searched, never proved; its docs say so.
- The template carries `.jinja` twins of the files whose content depends on the answer (the CI
  workflow, the spec, the trusted base, the deeper-verification page, ADR 0001), and a test keeps
  each twin in step with its plain file.
- The evidence bundle requires the `lean` job only where the Lean model's folder exists
  (`required_jobs` in `tools/evidence.py`).
- A project can add the model later with `copier update --data formal_model=true`
  ([deeper-verification.md](../deeper-verification.md#the-formal-model-is-opt-in)).

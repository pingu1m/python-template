# Spec package: <domain>

<!-- Copy to specs/<domain>.md. spec-evidence skips files whose name starts with "_". -->

- **Owner:** <!-- @team or @person; set it in one place, like .github/CODEOWNERS -->
- **Status:** draft | approved
- **Version:** 1 (YYYY-MM-DD): <one-line reason>
- **Implemented by:** <!-- paths -->

## Purpose

## Contract

<!-- Decider domains: the command table (command / allowed when / effect / rejected with). -->

## Requirements

| Id | Requirement (EARS) | Evidence |
|---|---|---|
| `R1` | WHEN <trigger> THE SYSTEM SHALL <response> | property `test_...` / contract `contracts/<domain>/<name>.scenario` |

## Invariants and the evidence for each

| Id | Invariant | Evidence |
|---|---|---|
| `replay-matches` | replaying the stored events reproduces the live state | property `test_...` |

## Interfaces

<!-- Links to the API schema, event schema or statechart this domain publishes; each checked by the gate. -->

## Non-functional

<!-- Each with a number and a check: latency budget, availability (docs/slo.md), accessibility. -->

## Examples and counterexamples

## Assumptions

## Changes

<!-- Per version: ADDED / MODIFIED / REMOVED requirement ids, and why. Never rewrite an accepted
version; write a new one. -->

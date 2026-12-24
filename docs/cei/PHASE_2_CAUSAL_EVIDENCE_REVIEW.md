# CEI Phase 2 — Causal Evidence Review

**Status:** Additive proposal. Depends on Phase 1 causal-link and world-model contracts.

## Purpose

Provide a deterministic completeness gate for reviewing causal claims before any independent scientific or domain review. This is not causal discovery, effect estimation, an identification proof, or a truth verifier.

## Required review dimensions

1. Temporal order.
2. Identification design.
3. Confounding.
4. Measurement validity.
5. Selection bias.
6. Alternative explanations.
7. Robustness.
8. Scope and transportability.

Each item records an outcome, evidence references, and reviewer reference. An item marked ADDRESSED without evidence and reviewer references is rejected.

## Decisions

- `INSUFFICIENT_EVIDENCE`: one or more dimensions are absent, unknown, or not addressed.
- `CONFLICTED_EVIDENCE`: at least one dimension is explicitly contradicted.
- `READY_FOR_INDEPENDENT_REVIEW`: all dimensions are marked addressed with references.

The final decision means only that the review packet is structurally complete enough to be handed to an independent reviewer. It does not establish that evidence is valid, assumptions are true, confounding is controlled, or a causal effect exists. No decision changes a `CausalLink` status.

## Boundaries

- No model/API calls and no external side effects.
- No automatic causal claim promotion.
- No numeric causal effect or counterfactual computation.
- No modification to TII, FactLifecycle, Al-Mizan, or memory storage.
- Human/domain review remains a separate authority boundary.

## Acceptance

Run `python -m unittest discover -s tests/cei -v`. Passing tests demonstrate deterministic contract behavior only.

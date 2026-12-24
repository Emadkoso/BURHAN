# CEI Phase 1 — Knowledge State and Causal World Model

**Status:** Additive implementation proposal, layered on Phase 0.  
**Compatibility:** Python standard library; Python >=3.9.  
**Core protection:** No edits to TII, FactLifecycle, Al-Mizan, existing memory stores, or provider adapters.

## Scope

Phase 1 adds immutable, in-memory contracts for:
- world entities and their typed attributes;
- explicitly non-causal relations (association, temporal, constraint, composition, dependency);
- a snapshot that checks identity uniqueness and rejects dangling references;
- causal links that carry an identification design, temporal-order assertion, evidence, assumptions, limitations, adjusted confounders, and scope.

The model is a data contract, not a causal discovery engine, simulator, persistent graph database, or autonomous experiment runner.

## Causal boundary

Association is not causation. A relation of type `ASSOCIATION` cannot be relabeled as a causal link. Causal links are stored separately and begin as `PROPOSED`. The contract does not infer or promote their status.

The strongest status available in this phase is `SUPPORTED_UNDER_ASSUMPTIONS`, deliberately not `VERIFIED` or `PROVEN`. It is rejected unless an identification strategy, design reference, temporal precedence, supporting evidence, explicit assumptions, limitations, and scope are supplied. The identification evidence must overlap the supporting evidence.

Even a structurally valid supported link is not proof that its assumptions hold. A later evaluation layer must independently assess design quality, confounding, measurement, selection, transportability, and alternative explanations.

## Snapshot invariants

- Entity and relation identifiers are unique within a snapshot.
- Every relation and causal link endpoint must exist in that snapshot.
- A snapshot is immutable after construction.
- Evidence and knowledge references are opaque identifiers; this layer does not reinterpret trust or truth.
- No automatic causal status transition or evidence promotion exists.

## Explicit non-goals

- No causal discovery from correlation.
- No counterfactual or structural causal model solver.
- No numerical effect estimation.
- No persistent writes or migration of existing BURHAN memory.
- No network calls, model-provider calls, or external side effects.
- No changes to Phase 0 contracts or existing core APIs.

## Acceptance

Run:

```bash
python -m unittest discover -s tests/cei -v
```

Acceptance requires all Phase 0 and Phase 1 tests to pass. A passing contract suite validates structural invariants only; it does not establish causal correctness or benchmark superiority.

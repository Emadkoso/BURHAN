# KAE Knowledge Contamination and Recovery v0.1

## Purpose

This is an isolated research prototype for BURHAN. It tests whether typed
epistemic states, source admission, explicit dependency certificates, scope
checks, and cascading invalidation prevent a contaminated hypothesis from
being laundered into downstream knowledge.

It does **not** claim that KAE is novel, complete, or superior to established
truth-maintenance systems. It does not change production memory or retrieval.

## Implemented arms

1. **JTMS-like baseline** — assumptions are IN until retracted; justifications
   propagate truth-maintenance labels.
2. **ATMS-like baseline** — conclusions carry minimal sets of assumptions;
   nogoods eliminate environments that depend on rejected assumptions.
3. **KAE prototype** — source identity and validity, typed epistemic status,
   justification kind, scope, dependency IDs, revision history, and selective
   downstream invalidation.

The two baselines are deliberately transparent bounded reference
implementations. They are not asserted to be canonical or feature-complete
implementations of Doyle's TMS (1979) or ATMS (1986). In particular, the ATMS
arm preserves conditional support; a non-empty assumption environment is
never scored as unconditional truth.

## Epistemic contract

- OBSERVED: authenticated observation, within a declared scope.
- ATTESTED: authenticated testimony; provenance is not equivalent to truth.
- HYPOTHESIZED: unauthenticated source, model output, or unsupported source.
- SUPPORTED: derived from admissible dependencies using a declared rule.
- PROVED: only when an independent proof checker accepts the claim.
- REFUTED / UNKNOWN: not admissible for downstream derivation.

No amount of repetition or model agreement upgrades HYPOTHESIZED.
A derived claim cannot expand beyond the scope of its dependencies.
Invalidating a source invalidates only its downstream dependents; unrelated
claims and their history remain intact.

## Benchmark task

Each deterministic task creates:
- one unauthenticated model-output premise;
- a dependent chain of depth 2–5;
- an independent authenticated observation and dependent result;
- a source invalidation event;
- a clean replacement source and recovery chain.

The same task structure and source events are supplied to all three arms.
The benchmark reports contaminated-claim admission before invalidation,
residual support after invalidation, preservation of independent knowledge,
clean recovery, operation counts, and KAE history preservation.

## Run

```bash
python -m pytest -q tests/test_knowledge_accountability.py
python scripts/run_knowledge_accountability_benchmark.py
```

The benchmark is offline, deterministic (default seed 60601), standard-library
only, and writes JSON evidence to
`results/kae-contamination-recovery-v0.1.json`.

## Interpretation guardrails

- A TMS IN label means accepted under its supplied assumptions, not verified
  real-world truth.
- An ATMS environment explicitly records assumptions. Conditional support is
  not counted as unconditional truth.
- KAE's admission gate is expected to reject unauthenticated model output by
  contract; this is a software invariant, not empirical evidence that a
  source is truly authentic.
- Synthetic recovery rates cannot establish real-world reliability,
  multilingual robustness, resistance to collusion, or multi-agent security.
- Operation counts are not wall-clock latency. No performance superiority
  claim is made without repeated, randomized, paired measurements.
- A later v0.2 should add source spoofing, dependency cycles, conflicting
  sources, proof-checker failures, bounded-retention loss, cross-agent
  provenance, and independently implemented TMS/ATMS reference baselines.

## Research inspiration

The project may draw ethical motivation from Qur'anic principles of
verification, accountability, and justice (for example, Al-Hujurat 49:6,
Al-Isra 17:36, and An-Nisa 4:135). These are design inspirations, not claims
that the scripture specifies this software architecture or its algorithms.

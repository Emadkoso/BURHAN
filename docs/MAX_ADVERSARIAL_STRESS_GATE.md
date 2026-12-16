# Maximum adversarial evidence stress gate

Status: proposed test gate; results must come from GitHub Actions, not from this document.

## Scope

The suite applies deterministic hostile traces to SENTIENCE's native EvidenceTracker and BeliefStore. It is designed to expose bounded-memory, eviction, stale-data, duplicate-flood, trust-clamp, deterministic-replay and per-tick update-budget defects.

## Workload

- 20,000 seeded mixed operations over 32 source identities and a 128×128 coordinate domain.
- Evidence capacity capped at 127; claim age capped at 64 logical steps.
- Invariant checks after every operation: pending counter equals actual stored claims, capacity is never exceeded, source trust remains in [0.02, 0.98], and no empty coordinate buckets remain.
- Repeat the exact 20,000-operation trace and compare canonical final snapshots.
- 10,000 identical-claim flood against one source and coordinate.
- 4,096 unique claims against a capacity of 257, followed by contradictory direct observations and stale-claim accounting.
- 2,000 visible cells delivered in one tick against a seven-update budget.
- 32 interleaved independent NPCBrain instances × 256 ticks each (8,192 total steps), each receiving a unique false report, direct correction, then blocked-motion pressure; verify no cross-agent evidence leakage, bounded memory, finite outputs, and per-agent correction.

## Acceptance

All assertions must pass on the existing CI Python matrix (Python 3.9–3.12). This gate does not claim competitive superiority, game-world quality, Unity runtime compatibility, or performance superiority. It is a deterministic hostile-input regression suite for the evidence/memory-budget subsystem only.

## Known limits

The test is intentionally offline and uses no model. It does not simulate a full game, multiple NPC scheduling, navigation, combat, social coordination, or human-like deception. Those require a separate scenario harness and measured baselines.

## Reproduction

Run with `python -m pytest tests/test_max_adversarial_evidence_stress.py -q`. The full repository CI matrix remains the authoritative execution record.

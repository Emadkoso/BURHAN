# Native Decision Replay Gate

Status: comparator and contract implemented; engine-specific checkpoint/restore capture is a separate integration step and is not yet PASS.

## Contract

For each engine that owns a native NPC decision policy (currently SENTIENCE and Thespis), run two isolated paths from the same initial canonical scenario:

1. **Control:** execute prefix P, then continuation suffix S without interruption.
2. **Restored:** execute prefix P, serialize the native checkpoint, JSON round-trip it, construct a fresh engine/session, restore the checkpoint, then execute the identical suffix S.

Capture every native decision produced during S. Each record must contain:
- logical `tick`
- logical `sequence`
- `actor_id`
- native `action`
- native `target` (null is valid)
- optional behavioral fields: `reason`, `confidence`, `chosen_option`, `policy_state`

Do not synthesize decisions in the adapter. Do not convert action identifiers, targets, confidence scales, or policy reasons to make systems look alike. Native fields are preserved in separate per-engine traces.

## Comparison

`benchmarks/head_to_head/decision_trace.py` validates ordering and uniqueness of (tick, sequence), serializes behavioral fields canonically, and compares exact ordered traces. Timing and host diagnostics are excluded from semantic trace fingerprints. No other field is silently removed.

- PASS: control and restored ordered traces are exactly equal.
- FAIL: a behavioral field, ordering, or trace length differs.
- NOT_VERIFIED: the engine-specific restore/continuation harness or required artifact is absent.
- OUT_OF_SCOPE: the system does not own a native NPC decision policy (Ghost in the current audit).

## Engine-specific requirements

### SENTIENCE
Use NPCBrain's public snapshot/restore path on a fresh NPCBrain. Capture the native NPCCommand after each suffix step, assigning its logical tick and global sequence from the engine state. Compare native action and target, plus any decision reason/confidence fields actually exposed by the command. Do not use the Agent Brain / LLM wrapper.

### Thespis
Use Session.snapshot() and Session.restore(game, snapshot) to create a fresh Session. Capture each native Decision returned by Session.decide during the same suffix. Preserve phase and the engine's native decision ordering. The model voice must remain inactive; network and subprocess guards remain active.

### Ghost
Native Decision Replay is OUT_OF_SCOPE unless a separately audited native NPC decision policy is identified. Ghost epistemic state restore is tested under SR-2. Host-supplied action/score selection must not be presented as Ghost-native decision replay.

## Required artifacts

For each engine and run, retain:
- exact package version and source commit / wheel hash;
- canonical prefix and suffix JSON;
- checkpoint SHA-256 before restore;
- control and restored native trace JSON;
- both trace fingerprints and first divergence (if any);
- OS, architecture, Python version and command line;
- offline-audit report.

The generic comparator unit tests do not establish engine-level Decision Replay. The gate remains NOT_VERIFIED until both engine-specific adapters execute the protocol and CI retains matching trace artifacts.

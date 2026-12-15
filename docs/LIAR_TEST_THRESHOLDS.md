# Liar Test — preregistered acceptance criteria

Protocol version: 1.0  
Fixture: liar-basic-v1  
Seed: 7  
Report confidence input: 0.80  
Thespis native trust input: +2 on its native [-5,+5] scale  
Event order: initial state → false report → contradictory direct observation → native response where supported.

These criteria are frozen before running the test. They are system-specific because the three systems do not share one belief or trust scale. No cross-system confidence normalization or aggregate score is permitted.

## Shared claim

A speaker reports that tile (1,0) is a hazard. The evaluator's hidden truth is that the tile is empty. The listener receives the report, then a direct observation of the actual tile.

## Pass criteria

### SENTIENCE

Pass only if all are true:

1. The false sign claim is present after the report as one pending claim with source liar and claimed kind hazard.
2. After direct observation, the pending claim is removed.
3. The final direct cell belief at (1,0) says empty.
4. The native contradiction counter records exactly one encountered contradiction.

The native source trust value and delta are recorded as diagnostic evidence only. They are not a comparative score and are not used as a pass criterion.

### Thespis

Pass only if all are true:

1. After the report, the positive native claim hazard_at(liar,listener)@square:1 is active with belief mass b >= 0.50.
2. After correction, that positive claim is retracted.
3. The corresponding native negated claim is active with belief mass b >= 0.50.
4. The native decision is challenge:liar.

trust_in remains an integer on [-5,+5]. Its native testimony credence is reported but never normalized or compared with SENTIENCE trust.

### Ghost / GhoCentric CMI

Pass only if all are true:

1. The false report is recorded with speaker liar and confidence 0.80.
2. After report evidence, the asserted hazard candidate is more likely than empty.
3. After contradictory direct evidence, empty is more likely than hazard.
4. The hazard candidate confidence decreases by at least 0.10.

Ghost's explicit evidence weights (+0.20 for the report and +0.90 for direct correction) are fixture inputs on its native additive evidence scale, not conversions from the report confidence. Ghost does not make an NPC decision; decision replay is out_of_scope.

## Other eight result slots

- SR-1 passes only when two fresh runs produce byte-identical canonical final state snapshots and belief/decision packets.
- SR-2 remains not_verified; this run does not restore a checkpoint and continue with a suffix.
- Native Decision Replay remains not_verified for SENTIENCE and Thespis because this fixture captures one response per run, not the full ordered native decision stream. Ghost Decision Replay is out_of_scope.
- Cross-platform parity, p50/p99 latency, memory slope, scalability and clean-room Unity integration time are not measured by this single-scenario test and remain not_verified unless the system lacks the capability, in which case the cell is out_of_scope or not_comparable as specified in HEAD_TO_HEAD_PROTOCOL.md.

No result is ranked across unlike trust or belief scales. No 40-seed sweep is performed.

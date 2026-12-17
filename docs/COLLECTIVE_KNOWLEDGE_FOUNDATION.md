# Collective Knowledge Foundation (Experimental)

## Scope
An isolated deterministic foundation. It does not implement consensus, trust propagation,
pub/sub, or automatic action sharing. NPCBrain and Agent Brain policies are unchanged.

## Data model
- Claim: stable ID; identity over content, domain, scope, and context; lifecycle state;
  evidence references; parent claims.
- Evidence: reporter, source, kind, outcome, optional observation ID, and parent evidence IDs.
- Dependency graph: derived-from edges. Revocation re-evaluates descendants rather than deleting them.
- Event log: append-only SHA-256 hash chain; JSON replay verifies and reconstructs state.

## Revocation
A revoked claim does not automatically revoke every descendant. A descendant with surviving
supporting evidence whose root lineage does not depend on the revoked claim may remain
SUPPORTED. A descendant that has lost support becomes CONTESTED. History is retained.

## Independence metric
The pairwise heuristic discounts shared root-lineage overlap, shared observation IDs (factor
0.4), and caller-supplied agent correlation (factor 1-correlation). It is not a probability,
proof of truth, or consensus decision. Correlation is not inferred from agent identity.
No threshold, including 2.0, is activated.

## Determinism and limits
No wall-clock timestamps are included. Identical operations in identical order produce
identical logs. Hash chaining is tamper-evident, not a signature or access-control system;
an attacker able to rewrite the whole log can recompute hashes. Persistence is caller-managed.
This is an in-memory, dependency-free reference implementation.

## Acceptance tests
Claim identity scoping, copied lineage, shared-frame discount, correlation discount,
dependent re-evaluation with independent evidence, deterministic replay, and tamper detection.


## Calibration and lifecycle extension
The independence rubric now uses explicit reference classes: same reporter+same frame 0.0;
same reporter+different frames 0.3; different reporters+same source 0.4; different
reporters+different sources without distinct observation IDs 0.7; and different
reporters+different sources+distinct observation IDs 1.0. Shared evidence roots reduce
the score by lineage overlap, and caller-supplied correlation applies an additional
discount. These are design calibration anchors, not empirically learned probabilities.
A 100-pair deterministic fixture checks all five classes within ±0.15.

Cascade policy: descendants without surviving independent support become CONTESTED;
they are not automatically REVOKED because derivation alone does not prove falsity.
A descendant with surviving support outside currently revoked evidence roots can remain
SUPPORTED. Reinstatement requires new supporting evidence distinct from the revocation
evidence, preserves the historical revocation fields/events, and re-evaluates descendants.
No consensus threshold is activated by these tests.

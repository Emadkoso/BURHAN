# Collective Knowledge Foundation (Experimental)

## Scope
An isolated deterministic foundation. It does not implement consensus, trust propagation,
pub/sub, or automatic action sharing. NPCBrain now uses Commons reliability only to prioritize provisional hypotheses; irreversible interaction is guarded by Tabayyun. Agent Brain policy is unchanged.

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


## Source reputation, claim support, and Tabayyun execution gate

The Commons source/domain score is a historical source-reliability prior. It may
prioritize a reported claim for reversible investigation, but it is not evidence
that the current claim is true. NPCBrain labels these selections
`provisional_claim_*`; it does not label them verified or supported.

The Tabayyun gate is fail-closed at the irreversible interaction boundary:
- Directly observed claim targets are eligible for normal goal/key/cache handling.
- A target that remains only a provisional reported claim cannot trigger
  `INTERACT`; NPCBrain defers instead.
- The gate API can accept independent claim-specific corroboration only when a
  caller has already established that the evidence concerns the exact same claim
  and is genuinely independent. The current Commons cold-start integration does
  not yet produce this claim-support object, so it cannot authorize an action.
- Historical source reliability is not an input to the gate.

Reversible navigation toward a provisional hypothesis is permitted as information
gathering. It is counted as a provisional hypothesis, not as a verified decision.
The cold-start report separately records wrong provisional hypotheses and
unverified final interactions. The required invariant is zero unverified final
interactions. This is an execution-boundary guarantee for the current NPCBrain
`INTERACT` path, not a claim of zero errors in every possible host integration.

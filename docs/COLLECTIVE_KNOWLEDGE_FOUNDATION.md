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

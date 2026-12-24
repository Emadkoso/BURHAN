# CEI Phase 5 — Controlled Execution Fabric

## Scope

Additive protocol contracts for bounded execution requests, preflight review,
explicit approval binding, immutable event records, and independent verification.
No existing BURHAN kernel, memory, model adapter, or runtime is modified.

## Protocol

1. An immutable `ExecutionRequest` describes one action. Raw parameters are
   represented by a SHA-256 digest rather than embedding secrets or payloads.
2. Six preflight dimensions are required: authorization scope, action bounds,
   reversibility/rollback, data handling, risk review, and success/stop conditions.
3. Any FAIL blocks readiness. UNKNOWN or missing checks remain insufficient.
   Complete PASS yields only `READY_FOR_APPROVAL`.
4. Approval binds to the exact request fingerprint and has a finite validity
   window. A permit is issued only after approval and before expiry.
5. The first ledger event must be STARTED and requires the matching permit.
   Exactly one terminal event may follow. Sequence numbers and timestamps are
   monotonic; SUCCEEDED requires output references.
6. Independent verification requires a successful terminal event, evidence
   covering every output, success-criteria references, and a verifier distinct
   from the executor.

## Security and epistemic boundaries

- This is a protocol model, not a secure authorization service. Identity
  authentication, signatures, revocation, trusted clocks, durable storage, and
  tamper-evident remote audit require a trusted host layer.
- The ledger is immutable at the Python value/API level, not cryptographically
  tamper-proof storage.
- Verification validates record linkage and role separation, not evidence truth.
  The independent verifier must inspect the actual outputs.
- No shell runner, network client, scheduler, tool caller, or execution adapter
  is included. No external side effects or API calls are performed.
- No automatic learning, hypothesis promotion, causal-claim promotion, or
  knowledge-state update occurs.
- A permit is not a safety certification. Domain-specific legal, ethical,
  privacy, and safety review remains necessary for real-world actions.

## Acceptance

Run: `python -m unittest discover -s tests/cei -v`

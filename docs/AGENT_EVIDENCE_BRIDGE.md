# Governed Agent Evidence Verification Bridge

## Purpose
This optional host-side adapter upgrades agent `evidence_refs` from recorded
strings to references resolved and checked by BURHAN's existing native path.

## Trust boundary
- Workers return summaries and evidence reference IDs only.
- A trusted host resolver retrieves authoritative registry records and builds
  the native Warrant request and EBI transition.
- Trusted issuer keys are injected into `HMACEvidenceRegistryVerifier` by
  the host; they are never accepted from worker output or task JSON.
- Worker refs must exactly match resolved registry IDs; duplicates, omissions,
  and extra references are rejected.
- Native `EnforcementGate` performs evidence-attestation verification,
  Warrant evaluation, EBI evaluation, and UDT integrity/gap checks.
- UDT replay re-executes recorded Warrant and EBI inputs. Verification succeeds
  only when GATE allows the result and replay is VERIFIED.
- Independent governance review remains required; this is not self-approval
  and grants no repository-write or merge authority.

## Configuration
Construct `EvidenceVerificationBridge` with a host-configured verifier and
trusted resolver returning both `warrant_request` and `ebi_transition`.
Pass it to `AgentRuntime(..., evidence_bridge=bridge)`. When configured, a
failed resolution, attestation, native decision, or replay is rejected and
requeued. When omitted, legacy runtime behavior is unchanged; recorded refs
must not be described as verified.

## Limits
HMAC authenticates a statement from a configured shared-key issuer; it does
not prove the statement true or establish issuer legal authority. This bridge
does not provide a truth oracle, sandbox, external checkpoint, or autonomous
consequential action.

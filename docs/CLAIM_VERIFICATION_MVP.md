# SENTIENCE Claim Verification MVP

## Product promise

**A model may propose a claim. SENTIENCE rejects it unless the host supplies current, independently verified evidence bound to that exact claim.**

This MVP targets one rejection condition: a claim with no qualifying evidence. It does not detect lies, independently search the web, establish source authenticity, or prove that a source entails a claim.

## Python API

```python
from sentience.al_mizan import EvidenceItem
from sentience.verification import verify

claim = "The account holder lives in Amman"

result = verify(claim, [
    EvidenceItem(
        evidence_id="record-17",
        source="trusted_registry:record-17",
        quote="Residence field: Amman",
        confidence=0.96,
        verified=True,  # Set only after independent host-side validation.
        superseded=False,
        claim=claim,    # Exact claim this evidence was checked against.
    )
])

# {"status": "accepted", "source": "trusted_registry:record-17",
#  "rejection_reason": None}
```

With no evidence, mismatched claim binding, unverified evidence, superseded
evidence, or evidence below the configured threshold, the API returns
`status="rejected"`, no source, and a machine-readable rejection reason.

## Trust boundary

- The model's own assertion is not independent evidence.
- A model-generated citation is not verified merely because it is formatted as a source.
- The host application must retrieve/check the source and bind its excerpt to the exact claim.
- `verified=True` is a host attestation, not a cryptographic proof or an automatic source check.
- The current gate checks evidence metadata and exact claim binding; it does not perform semantic entailment or fact-check the source contents.
- Confidence is evidence metadata, not a calibrated probability that the claim is true.

## Current MVP boundary

The repository already includes an OpenAI-compatible chat adapter that can wrap a host-supplied model. This change adds the claim-level rejection API and tests. It does **not** add a hosted HTTP service, automatic source retrieval, Claude/OpenAI credentials, or a completed live-provider demo. Those require a trusted evidence-acquisition adapter and provider configuration.

## Acceptance tests

The test suite covers missing evidence, evidence bound to a different claim,
unverified and superseded evidence, low confidence, accepted verified evidence,
normalization, and close competing evidence. A passing unit test demonstrates
the gate's specified behavior only; it does not establish real-world truth.

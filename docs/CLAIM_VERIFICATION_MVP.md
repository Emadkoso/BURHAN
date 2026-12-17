# SENTIENCE Claim Verification MVP

## Current behavior

The public `verify(claim, evidence)` API first checks exact claim binding and
AL-MIZAN evidence metadata. If those checks fail, it returns `rejected`.
If metadata checks pass and no semantic checker is configured, it returns `capability_limited`.
When a semantic checker is supplied, it must return exactly one of SUPPORTS,
CONTRADICTS, UNRELATED, or INSUFFICIENT. Only SUPPORTS can produce `accepted`;
CONTRADICTS and UNRELATED are rejected, and INSUFFICIENT returns `uncertain`.

It does **not** return `accepted` merely because metadata is eligible.

## Example

```python
from sentience.al_mizan import EvidenceItem
from sentience.verification import verify

claim = "The account holder lives in Amman"
result = verify(claim, [
    EvidenceItem(
        evidence_id="record-17",
        source="independently_checked_registry:record-17",
        quote="Residence field: Amman",
        confidence=0.96,
        verified=True,  # Host attestation after independent source validation.
        superseded=False,
        claim=claim,
    )
])

# {
#   "status": "capability_limited",
#   "source": "independently_checked_registry:record-17",
#   "rejection_reason": "semantic_verification_unavailable"
# }
```

Without a semantic checker, even a quote that appears to support the claim
receives `capability_limited`. The optional LLM adapter treats the quote as
untrusted data and requests a strict JSON verdict. A malformed response or
provider error fails closed as `capability_limited`; it never accepts.

## Trust boundary

- The model's own assertion is not independent evidence.
- A model-generated citation is not verified merely because it is formatted as a source.
- The host application must retrieve/check the source and bind its excerpt to the exact claim.
- `verified=True` is a host attestation, not a cryptographic proof or an automatic source check.
- Confidence is evidence metadata, not a calibrated probability that the claim is true.
- Metadata eligibility is not semantic entailment and does not establish objective truth.

## Current MVP boundary

The repository includes an OpenAI-compatible chat adapter that can wrap a
host-supplied model. This change does not add a hosted HTTP service, automatic
source retrieval, source-authenticity proof, semantic entailment, or a completed
live-provider demo. Those require a trusted evidence-acquisition adapter and
an independently evaluated semantic verification component. The 100-case
candidate dataset and its review protocol are documented in
`SEMANTIC_VERIFICATION_EVAL.md`; its labels remain pending independent human review.

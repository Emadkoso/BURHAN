# SENTIENCE / AL-MIZAN — Current Limitations

## Meaning of decision states

- `rejected`: a mandatory metadata or evidence-policy condition failed.
- `uncertain`: reserved for a future explicit inconclusive semantic result;
  the current claim-level API does not yet produce this state.
- `capability_limited`: metadata checks passed, but the system lacks a
  semantic checker needed to assess whether the quote supports the claim.
- `accepted`: must mean that the claim passed every verification stage
  required by the configured policy. It must not mean metadata-only success.

## Current implementation

The claim-level `verify()` API currently performs exact claim binding and
AL-MIZAN metadata assessment. It does not understand the semantic relationship
between a quote and a claim. Therefore, metadata-eligible evidence returns
`capability_limited`, not `accepted`.

The lower-level `AlMizanGovernance.assess()` may return
`EvidenceDecision.ACCEPT`; that means only that the supplied evidence metadata
passed its configured policy. It is not a semantic or factual verdict.

## Trust boundaries

- `verified=True` is a host attestation. A model must not self-assign it.
- A source label or URL supplied by a model does not prove source authenticity.
- A confidence score is metadata, not a calibrated probability of truth.
- Self-critique by the same LLM is not independent verification.
- Prompt-injection pattern matching, when added, will be a warning signal and
  not a complete security boundary.

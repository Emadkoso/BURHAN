# SENTIENCE / AL-MIZAN — Current Limitations

## Meaning of decision states

- `rejected`: a mandatory metadata or evidence-policy condition failed.
- `uncertain`: returned when a configured semantic checker returns
  INSUFFICIENT because the quote cannot decide the claim-evidence relation.
- `capability_limited`: metadata checks passed, but the system lacks a
  semantic checker needed to assess whether the quote supports the claim.
- `accepted`: must mean that the claim passed every verification stage
  required by the configured policy. It must not mean metadata-only success.

## Current implementation

The claim-level `verify()` API performs exact claim binding and AL-MIZAN
metadata assessment. Without a configured semantic checker, metadata-eligible
evidence returns `capability_limited`. With a checker, only SUPPORTS returns
`accepted`; CONTRADICTS and UNRELATED are rejected, and INSUFFICIENT returns
`uncertain`. Checker errors or malformed verdicts fail closed.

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

## Semantic claim-evidence assessment

- The optional LLM semantic checker classifies only the relationship between a supplied claim and quote. It does not validate source authenticity or establish objective truth.
- Only SUPPORTS can produce accepted. CONTRADICTS and UNRELATED are rejected; INSUFFICIENT returns uncertain. Missing, malformed, or failing checker output returns capability_limited.
- The 100-case bilingual evaluation file is a candidate draft with 25 examples per verdict. It is not a human-verified gold set; all records remain pending independent review. No accuracy claim may be made from it until review and a separate blind holdout are complete.
- The model used to generate a claim must not be treated as an independent source verifier. Host-side source validation and exact claim binding remain mandatory.

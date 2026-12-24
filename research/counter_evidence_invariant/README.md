# Counter-Evidence Coverage Invariant (Research)

This is an isolated, offline research check. It is not imported by the BURHAN
runtime and does not modify KAE, TII, Al-Mizan, Al-Mudarra'a, or the public API.

## Run locally

From the repository root:

```bash
python -m unittest research.counter_evidence_invariant.test_counter_evidence_invariant -v
```

The module also exposes `run_suite()` and can be run directly:

```bash
python research/counter_evidence_invariant/test_counter_evidence_invariant.py
```

## Enforced contract

- Every `REFUTE` evidence ID must be present in `reviewed_ids`.
- Evidence IDs must be non-empty and unique within the bundle.
- Review IDs must be unique and must resolve to evidence in the bundle.
- Every reviewed `REFUTE` must have an explicit allowed disposition.
- `acknowledged_and_refuted` requires a non-empty rationale.
- An optional SHA-256 fingerprint binds the review to the exact serialized
  evidence bundle. The caller must persist the review-time fingerprint and
  provide it again at the decision boundary.

## Status semantics

- `OMITTED_COUNTER_EVIDENCE`: a REFUTE item was not reviewed.
- `INVALID_DISPOSITION`: the review disposition is missing or unsupported.
- `MISSING_REJECTION_RATIONALE`: a REFUTE item was rejected without a reason.
- `BUNDLE_CHANGED_AFTER_REVIEW`: the supplied review-time fingerprint differs
  from the current bundle fingerprint.

## Explicit limitations

A passing result proves only that the defined process checks passed. It does
not prove that a REFUTE item is true, that a rationale is logically sound, or
that a model understood the evidence. This check does not make semantic
judgments and must not be treated as a truth verifier.

No production integration, CI workflow, deployment, PR, or merge is included.

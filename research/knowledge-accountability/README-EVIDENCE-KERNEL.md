# KAE Evidence Kernel Prototype

This is a separate experimental kernel. It does not replace the KAE v0.1 benchmark or production BURHAN components.

## Run

```bash
python -m pytest -q tests/test_kae_evidence_kernel.py
```

## Main capabilities

- four-valued claim states (UNKNOWN / SUPPORTED / REFUTED / CONFLICT);
- independent source-authentication and content-verification gates;
- AND premises within a justification and OR across alternative justifications;
- root-source provenance and conservative independence detection, requiring a shared scope;
- explicit scope-filtered state, admissibility, provenance, and independence queries;
- selective revocation by deterministic recomputation;
- evidence-backed undercut attacks on individual justifications;
- append-only, hash-chained event history;
- strict support/refutation polarity checks and typed verifier fields.

See [`KAE-EVIDENCE-ARGUMENTATION-KERNEL-v1.0.md`](KAE-EVIDENCE-ARGUMENTATION-KERNEL-v1.0.md) for the formal contract and limitations.

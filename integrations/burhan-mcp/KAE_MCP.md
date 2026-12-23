# BURHAN KAE MCP adapter — local signed evidence

The adapter exposes three KAE tools without changing the KAE kernel:

- `burhan_kae_add_signed_evidence(manifest, evidence_text)`: verify an Ed25519
  manifest against the host trust store, then append the verifier's results.
- `burhan_kae_assess_claim(claim_id, scope)`: return a scoped four-valued
  state, evidence metadata, provenance and independence assessment.
- `burhan_kae_verify_ledger()`: verify the local append-only hash chain.

## Trust boundary

MCP callers cannot set authentication flags, content-verification flags,
lineage, or trusted public keys. The only input that can cause KAE to accept
evidence is a manifest whose signature validates against a public key loaded
from the host-controlled trust store and whose evidence digest matches the
submitted evidence text. Invalid submissions are rejected before KAE changes;
they cannot reserve a manifest ID and block a later valid submission.

Set `BURHAN_KAE_TRUSTED_KEYS_PATH` to a JSON object mapping source IDs to
base64 Ed25519 public keys. In this local v1 format, `source_id` must equal
`issuer_key_id`. A missing trust-store file means no trusted issuers; a
malformed file fails startup. Never store private keys in this file or in Git.

The trust store and KAE ledger are separate host-controlled files. The default
KAE path is `BURHAN_STORAGE_PATH` followed by `.kae.json`. Signed evidence
admission requires this durable ledger path to be configured. One server
process at a time may write a given ledger file; an in-process lock serializes
requests, and writes use a temporary file plus atomic replacement. A failed
persistence attempt restores the in-memory KAE state.

## User-visible states

- `UNKNOWN`: no admissible signed evidence for the requested scope.
- `SUPPORTED`: admissible support evidence and no admissible refutation.
- `REFUTED`: admissible refutation evidence and no admissible support.
- `CONFLICT`: both support and refutation exist; this is non-admissible.

A valid signature authenticates the configured source and binds the manifest
to the submitted content digest. It does not prove that the claim is true,
that the source is unbiased, or that the evidence is current.

Raw evidence text and signatures are not persisted in this iteration. The
hash-chained KAE ledger preserves admission flags and metadata, but this
version cannot cryptographically re-verify the original evidence bytes after
restart. That limitation is explicit and should be addressed in a later,
separately reviewed manifest-archive design.

# Local signed-evidence verification (experimental)

This module is the first, local-only stage of the KAE signed evidence manifest
work. It verifies two separate properties:

1. Issuer authentication: an Ed25519 signature matches a public key that
   the local host has already configured as trusted.
2. Content integrity: the SHA-256 digest in the signed manifest matches
   the exact evidence bytes supplied for verification.

A manifest cannot introduce its own trusted public key, alter the trust store,
or assert that it is verified. Unknown issuers, invalid signatures, and changed
evidence fail closed.

## Manifest shape

A version 1 manifest contains schema_version, manifest_id, claim_id,
source_id, polarity, non-empty scope, evidence_sha256, issued_at,
issuer_key_id, and signature. The signature covers canonical UTF-8 JSON
for all fields except signature (sorted keys, compact separators).

## Local test authority

The tests generate a throwaway Ed25519 keypair at runtime. The private key is
never committed or persisted. The public key is passed to the verifier as
host-controlled configuration. This test key is not a BURHAN production
trust anchor and must never be reused for real evidence.

## Current boundary

This module does not fetch or authenticate external sources, establish a
production authority, decide whether a claim is true, or automatically insert
evidence into the KAE ledger. A valid signature proves only that the configured
issuer signed the manifest and that the supplied evidence bytes match its
digest. KAE still evaluates scope, polarity, lineage, independence, conflicts,
and admissibility separately.

The next integration step should inject the host-managed verifier into the
MCP/KAE service boundary. Client-supplied source_authenticated,
content_verified, derived_from, or public keys must never be accepted as
authority. Until that integration is implemented, this verifier is a local
library component and no MCP tool behavior changes.

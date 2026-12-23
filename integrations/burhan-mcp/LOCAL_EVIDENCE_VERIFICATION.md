# Local signed-evidence verification and KAE integration (experimental)

## What the user experiences

A caller submits evidence text plus its signed manifest. BURHAN validates the
manifest schema, verifies the Ed25519 signature against a public key configured
by the local host, and checks the exact UTF-8 evidence digest. Only a submission
that passes both cryptographic checks is appended to KAE. The model cannot set
trust flags, supply lineage, or add trusted public keys.

Invalid signatures, unknown issuers, and digest mismatches are rejected before
KAE mutation. Rejected requests do not reserve manifest IDs; this prevents an
untrusted caller from pre-empting a legitimate evidence ID.

KAE then evaluates the claim in the requested scope and returns UNKNOWN,
SUPPORTED, REFUTED, or CONFLICT. CONFLICT remains non-admissible; signature
verification does not establish truth.

## Local trust store

Set BURHAN_KAE_TRUSTED_KEYS_PATH to a host-managed JSON file whose keys are
source IDs and whose values are base64-encoded raw Ed25519 public keys:

    {
      "local-test-source": "BASE64_PUBLIC_KEY"
    }

For this local v1 contract, source_id and issuer_key_id must be identical.
This binds the authenticated key identity to the source identity and prevents
a valid signer from naming an arbitrary source in its signed manifest.

If the file does not exist, the trust set is empty and all otherwise valid
manifests remain inadmissible. A malformed trust file fails server startup.
Never put private keys in this file or in the repository.

## Manifest and evidence

The signed v1 manifest contains schema_version, manifest_id, claim_id,
source_id, polarity, scope, evidence_sha256, issued_at, issuer_key_id, and
signature. The Ed25519 signature covers canonical UTF-8 JSON for all fields
except signature (sorted keys, compact separators). The evidence bytes are
hashed as UTF-8 when supplied as text.

The KAE evidence ID is manifest_id. Raw evidence text and the detached
signature are not persisted. KAE stores the signed digest's associated
verification outcome and claim/source/scope metadata in its hash-chained
ledger. The digest returned by the tool is the digest covered by the signed
manifest, not a newly calculated substitute.

## MCP tools

- burhan_kae_add_signed_evidence(manifest, evidence_text): verify and append.
- burhan_kae_assess_claim(claim_id, scope): return the scoped four-valued state,
  provenance, independence assessment, and evidence metadata.
- burhan_kae_verify_ledger(): verify the local append-only ledger hash chain.

The trust store and KAE ledger are separate host-controlled files. The default
KAE path remains BURHAN_STORAGE_PATH followed by .kae.json. Signed evidence
admission fails if no durable KAE storage path is configured.

Within one MCP server process, an in-process lock serializes KAE admission and
assessment. Ledger writes use a same-directory temporary file, flush and fsync
the file, then atomically replace the ledger; the directory entry is fsynced
where the platform supports it. If persistence fails before completion, the
in-memory KAE kernel is restored to its pre-request snapshot. Run only one
writer process per ledger file; cross-process locking is not implemented.

## Explicit limitations

This is a local test integration, not a production authority system. A valid
signature proves that a configured key signed the manifest and that the
submitted content matched its signed digest at intake. It does not prove the
claim is true, that the source is unbiased, or that the evidence is current.
The local test private keys are generated only inside tests and never stored.

The raw evidence and signature are not stored in the KAE kernel ledger, so
this iteration cannot re-hash the original evidence bytes or independently
re-verify the detached signature after restart. The hash-chained KAE ledger
protects its stored metadata against undetected alteration, but it is not a
substitute for an archived signed manifest or the original evidence. A later,
separately reviewed stage can add a privacy-conscious evidence archive without
changing the KAE kernel.

No changes are made to BURHAN core, main, CI, deployments, or Railway.

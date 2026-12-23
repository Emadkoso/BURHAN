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

Set BURHAN_KAE_TRUSTED_KEYS_PATH to a host-managed JSON file. The legacy flat
map remains supported for Manifest v1/v2, but it does not establish independent
issuer-entity identity:

    {
      "local-test-source": "BASE64_PUBLIC_KEY"
    }

The preferred Trust Store v2 format separates organizations from keys and
explicitly authorizes each key for a finite set of source IDs:

    {
      "schema_version": 2,
      "issuers": {
        "org-A": {"status": "active"}
      },
      "keys": {
        "key-A-1": {
          "public_key": "BASE64_PUBLIC_KEY",
          "issuer_entity_id": "org-A",
          "allowed_source_ids": ["source-1", "source-2"],
          "status": "active"
        }
      }
    }

Only exact fields and active/revoked states are accepted. IDs must be non-empty,
trimmed, and contain no wildcard characters. Decoded Ed25519 public-key bytes
must be unique across key IDs and issuer entities. A revoked key or issuer
cannot admit new evidence. Legacy and v2 trust-store shapes cannot be mixed.

If the file does not exist, the trust set is empty and all otherwise valid
manifests remain inadmissible. A malformed trust file fails server startup.
Never put private keys in this file or in the repository.

## Manifest and evidence

Manifest v1 and v2 remain compatible with the legacy flat trust map. Manifest
v3 adds issuer_entity_id to the canonical signed payload. A v3 manifest is
accepted only with Trust Store v2, and the entity ID must match the entity
bound to issuer_key_id; source_id must also appear in that key's explicit
allowed_source_ids. The Ed25519 signature covers every version-specific
canonical field except signature (sorted keys, compact separators). Evidence
bytes are hashed as UTF-8 when supplied as text.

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

The raw evidence and detached signature are not stored in the KAE kernel
ledger, so this iteration cannot re-hash the original evidence bytes or
independently re-verify the detached signature after restart. The ledger
preserves the issuer_entity_id verified at admission, including for historical
events. Revoking a key or issuer blocks new admissions; it does not silently
rewrite prior ledger history or retroactively change the admission-time
verification record. The hash-chained ledger protects stored metadata against
undetected alteration, but it is not a substitute for an archived signed
manifest or original evidence. A later,
separately reviewed stage can add a privacy-conscious evidence archive without
changing the KAE kernel.

The KAE evidence kernel is extended only to persist an issuer entity identity
that the MCP verifier has already authenticated. Direct kernel evidence with
no explicitly verified entity identity remains UNKNOWN for issuer
independence; legacy events replay without an inferred entity identity.

No changes are made to main, CI, deployments, or Railway.

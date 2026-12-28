# Persistent Agent Evidence Registry and Runtime Binding

## What is now provided

`SQLiteEvidenceStore` is a host-owned, file-backed registry for immutable
signed HMAC evidence-registry records. It supports exact-ID retrieval,
duplicate prevention, revocation tombstones, record-digest checks, and an
integrity audit. Revoked, missing, and corrupted records are not returned.

`SQLiteEvidenceResolver` is the production integration boundary used as the
bridge resolver. It retrieves worker refs from that persistent registry,
constructs native Warrant and EBI inputs using host-only factories, binds the
exact stored records into the Warrant request, validates one-to-one premise
identity/source/span matches, and requires EBI claim evidence refs to match the
worker's refs exactly. By default, signed expiry metadata is mandatory and
GATE evaluates it against a host-generated UTC `as_of` time.

## Host configuration

Worker-provided evidence references are opaque IDs only; they are never interpreted as filesystem paths, URLs, SQL fragments, or trust-store selectors.

1. Provision issuer signing keys outside the repository and create a
   host-configured `HMACEvidenceRegistryVerifier` with the corresponding
   verification keys.
2. In the trusted ingestion process, create issuer-signed records with
   `sign_evidence_registry_record` and insert them using
   `SQLiteEvidenceStore.register_signed_record`. Never accept signing keys
   from workers or task payloads.
3. Supply host-owned `warrant_request_factory` and
   `ebi_transition_factory` functions. They must derive claim semantics,
   target scope, authority context, and native transition data from trusted
   host policy and retrieved records; do not copy worker assertions into a
   trusted premise without independent evaluation.
4. Construct `SQLiteEvidenceResolver` and pass it as the resolver to
   `EvidenceVerificationBridge`; pass the bridge to `AgentRuntime`.

## Failure and lifecycle behavior

- Unknown, revoked, corrupted, duplicate, expired, or signature-invalid
  evidence fails closed.
- Resolution exceptions and negative gate reports are written to the runtime
  audit journal; the assigned task is released and returned to the queue.
- Successful verification reports are persisted with the task and survive
  runtime restart. Independent governance review remains a separate step.
- Store records cannot be overwritten; revocation is a permanent tombstone.
  A new evidence version must receive a new evidence ID.
- The store digest detects accidental corruption but is not an external
  signature or a tamper-proof checkpoint. Production deployments should
  back up and independently checkpoint the database.

## Scope and limits

This is a durable local SQLite evidence backend and a host-controlled
integration interface, not an already-connected cloud KMS, enterprise
document store, external source crawler, or truth oracle. HMAC proves that a
configured shared-key holder signed the record; it does not prove the
underlying claim true or establish legal authority. A host must validate the
issuer and evidence content during ingestion.

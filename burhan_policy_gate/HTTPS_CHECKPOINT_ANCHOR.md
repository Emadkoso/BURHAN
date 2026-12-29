# HTTPS checkpoint anchor client contract

Example host integration:

    from policy_gate.checkpoint import publish_checkpoint, verify_checkpoint
    from policy_gate.https_anchor import HTTPSCheckpointAnchor

    anchor = HTTPSCheckpointAnchor.from_env(timeout=4.0)
    publish_checkpoint(receipt_store, anchor)
    print(verify_checkpoint(receipt_store, anchor)["status"])

The stdlib-only client requires an HTTPS endpoint and a bearer token of at
least 32 UTF-8 bytes. Configure BURHAN_CHECKPOINT_ANCHOR_URL and
BURHAN_CHECKPOINT_ANCHOR_TOKEN in the host environment. The token is never
included in errors or checkpoint payloads. TLS certificate and hostname
verification use Python's default trust store; redirects are rejected; response
bodies are capped at 64 KiB; network calls have a finite timeout.

## Required remote server contract

The client calls:

- GET /v1/checkpoints/{URL-encoded-store-id}: return the stored checkpoint
  JSON, or HTTP 404 if no checkpoint exists.
- POST /v1/checkpoints/{URL-encoded-store-id}: accept
  {"expected_sequence": integer|null, "checkpoint": {...}} and return
  {"checkpoint": {...}}. HTTP 409 means the compare-and-set precondition
  failed.

The server MUST atomically compare the current sequence with
expected_sequence, then reject rollback and same-sequence/different-head
replacement before committing the new checkpoint. It must authenticate reads
and writes, isolate tenants by store identity, and persist checkpoints outside
the Policy Gate host/database/credential boundary. A client-side check followed
by a non-atomic server write is NOT sufficient.

This repository supplies the HTTPS client adapter and transport-contract tests,
not the remote server, its durable storage, tenant isolation, deployment,
independent credentials, or operational monitoring. Until a separately
operated endpoint is deployed and tested, this is an integration client—not a
completed independent anchor or production assurance claim.

# Synchronous external checkpoint commit

## Contract

When external checkpoint mode is enabled, Policy Gate does not return a completed
HTTP 200 decision or stored receipt until the independent checkpoint service has
acknowledged and the client has read back the exact current receipt-ledger head.

The required order is:

1. Evaluate the policy request.
2. Persist the signed receipt locally. With external commit enabled, an
   Idempotency-Key is mandatory.
3. Acquire a SQLite BEGIN IMMEDIATE write reservation on the receipt database.
   This reservation is shared across processes using the same SQLite file.
4. Compute the deterministic receipt-chain snapshot while writers are blocked.
5. Load the external checkpoint. Reject an anchor ahead of the local ledger or
   a same-sequence/different-head conflict, or a lower-sequence checkpoint that does not
   match the exact local ledger prefix. Otherwise publish the new head using
   the anchor's atomic compare-and-set contract.
6. Read the checkpoint back and compare sequence and head hash.
7. Release the SQLite reservation and only then return HTTP 200 with
   the HTTP header X-BURHAN-Commit-Status: externally_committed.

A local receipt write alone is not an externally committed decision.

## Failure and retry behavior

- Anchor unavailable before publication: return HTTP 503 with
  commit_status=PENDING. The local receipt may exist, but the caller has not
  received a completed decision.
- Anchor stores the checkpoint but the response is lost: return HTTP 503 if the
  client cannot confirm the write. A retry with the same idempotency key loads
  the existing receipt, verifies the remote head, and returns that same receipt
  only after confirmation.
- Process crash before external publication: no HTTP 200 was returned. A retry
  resumes confirmation for the durable idempotent receipt.
- Process crash after external publication but before HTTP response: retry
  confirms the already-published head and returns the same receipt.
- Local database restored behind the external anchor: fail closed with
  local_ledger_rollback_detected; do not return a completed decision.
- Concurrent requests sharing the receipt database: the SQLite write
  reservation serializes the snapshot-and-anchor phase. The external service
  still must enforce atomic CAS across all clients.

## Configuration

Set the following on the Policy Gate host:

- BURHAN_CHECKPOINT_REQUIRED=1
- BURHAN_ATTESTATION_SECRET=<stable-secret-of-at-least-32-bytes>
- BURHAN_CHECKPOINT_ANCHOR_URL=https://<independent-anchor-host>
- BURHAN_CHECKPOINT_ANCHOR_TOKEN=<tenant-scoped-secret-of-at-least-32-bytes>

External-commit mode refuses an ephemeral receipt-signing key so idempotent
retries remain verifiable after process restart. The HTTPS client verifies
certificates and hostnames, rejects redirects, and
uses a bounded timeout. The anchor must use storage and administrative
credentials independent from the receipt service. Never use the same SQLite
file or host privilege boundary for both services.

For tests or embedding, create_server(..., checkpoint_anchor=anchor,
require_external_checkpoint=True) injects an already-constructed anchor.
Supplying an anchor enables the required commit mode. Omitting the anchor and
leaving BURHAN_CHECKPOINT_REQUIRED unset preserves the legacy
local_persistence_only mode; this mode does not claim external rollback
protection.

## Scope and limits

The protocol proves that the configured anchor acknowledged the current
receipt-chain head before Policy Gate returned HTTP 200. It does not prove that
the policy decision is true, that the caller's downstream refund operation was
executed exactly once, or that a malicious operator controlling both trust
domains cannot collude. A lost HTTP response can still leave the caller
uncertain until it retries with the same idempotency key.

The SQLite reservation holds a local write lock during a bounded network call;
this intentionally trades write throughput for a simple cross-process ordering
guarantee. Load testing, operational monitoring, deployed-host separation,
backup/restore drills, and independent security review remain production gates.

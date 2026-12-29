# Synchronous external checkpoint commit

## Contract

When external checkpoint mode is enabled, Policy Gate does not return a completed
HTTP 200 decision or stored receipt until the independent checkpoint service has
acknowledged and the client has read back the exact current receipt-ledger head.

The required order is:

1. Evaluate the policy request.
2. Persist the signed receipt locally. With external commit enabled, an
   Idempotency-Key is mandatory.
3. Read the external checkpoint, then refresh the local receipt-ledger
   snapshot. Refreshing after the network read lets receipts committed during
   that read join the same checkpoint without an artificial sleep window.
4. If the anchor is behind, compare its head with the exact local ledger prefix
   and publish the refreshed head using the anchor's atomic compare-and-set
   contract. Do not hold a SQLite write transaction across network I/O.
5. On a CAS conflict, reload the anchor and re-evaluate the current local
   snapshot. Accept a newer anchor only when its sequence and head match the
   exact corresponding prefix of the shared local receipt ledger. A stable
   local ledger behind the anchor remains a rollback failure.
6. Read the checkpoint back and compare sequence and head hash. A concurrent
   publisher may have advanced beyond this request's snapshot; in that case,
   refresh local state and prove the newer anchored head is an exact local
   prefix before acknowledging it.
7. Return HTTP 200 only after the external read confirms the current local
   ledger head (or a newer confirmed head whose exact prefix is present locally),
   with X-BURHAN-Commit-Status: externally_committed.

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
- Concurrent requests sharing the receipt database: writers persist without a
  network-held SQLite write lock. They race using external atomic CAS; losing
  publishers re-read the latest checkpoint and validate its exact local prefix.
  This allows naturally overlapping requests to share one confirmed checkpoint
  without a fixed admission delay. The external service must enforce atomic CAS
  across all clients and provide strongly consistent reads after acknowledged
  writes.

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

The optimistic protocol removes the network-held SQLite write lock but depends
on a strongly consistent anchor read and atomic compare-and-set. It is bounded
to 16 CAS/re-read attempts and fails closed if contention does not converge.
Load testing, operational monitoring, deployed-host separation, backup/restore
drills, and independent security review remain production gates.

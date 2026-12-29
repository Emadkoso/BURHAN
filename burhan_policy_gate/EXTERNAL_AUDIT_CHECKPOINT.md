# External receipt audit checkpoints

## What this adds

`ReceiptStore.audit_snapshot()` computes a deterministic SHA-256 chain over the
ordered canonical receipt JSON and binds it to a persistent store identity.
`policy_gate.checkpoint` defines the host integration contract:

- `publish_checkpoint(store, anchor)` publishes the current sequence and head.
- `verify_checkpoint(store, anchor)` checks the local ledger against the
  latest independently retained checkpoint.
- The anchor must provide authenticated reads and atomic monotonic writes.

## Critical deployment requirement

The repository intentionally does **not** ship a cloud provider or claim that
an in-memory/file-local adapter is independent. A production `CheckpointAnchor`
must store checkpoints outside the SQLite database's host and privilege domain,
with separate credentials and access controls. It must reject sequence rollback
and same-sequence/different-head replacement atomically.

A checkpoint detects changes only relative to the last successfully published
state. If receipts are added after that point, verification returns
`checkpoint_stale`; publish a new checkpoint before treating the ledger as
fully current. To minimize the unanchored window, publish after each committed
receipt (or use a durable outbox and synchronous host policy). If the anchor is
unavailable, verification/publication raises `checkpoint_anchor_unavailable`;
do not report the ledger as externally verified.

## Status/error semantics

- `checkpoint_not_found`: no trusted checkpoint exists for this store.
- `checkpoint_anchor_unavailable`: the independent anchor could not be read or written.
- `tail_truncation_or_rollback_detected`: local receipt count is below anchor.
- `ledger_content_mismatch`: same sequence, different receipt-chain head.
- `checkpoint_stale`: local ledger has receipts beyond the last anchor.
- `local_ledger_rollback_detected`: publication attempted from an older local
  state than the external anchor.
- `same_sequence_checkpoint_conflict`: local content disagrees at an already
  anchored sequence.

The included `MemoryAnchor` is a unit-test double only. It is not durable,
remote, tamper-resistant, or suitable for deployment. No remote tamper-proof
storage or independent audit has been completed by this change.

## Operational limits

- A database and its metadata copied together retain the same store identity.
  The external head still detects a changed/truncated state after the latest
  checkpoint, but a bit-for-bit restore to exactly the anchored state is
  indistinguishable from that valid state.
- This is a receipt-ledger checkpoint, not a WORM archive, legal signature,
  proof of source truth, or guarantee that the host executed the real-world
  refund exactly once.
- HMAC receipt authenticity still depends on protecting the receipt secret.
  The checkpoint anchor must use a separate trust boundary.
- Back up and restore SQLite WAL databases using SQLite's supported backup
  mechanism; do not copy only the main database file while WAL writes are live.

"""Optimistic synchronous receipt commit protocol.

Concurrent writers persist receipts independently, then race to advance the
external checkpoint with compare-and-set. A losing writer re-reads the anchor
and verifies that the winning head includes its local ledger prefix. No SQLite
write lock is held across network I/O and no artificial admission delay is used.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Mapping

from .checkpoint import (
    CheckpointAnchorConflict,
    CheckpointError,
)


_MAX_CAS_ATTEMPTS = 16


def _validated_remote(remote: Any, store_id: str) -> Mapping[str, Any]:
    if not isinstance(remote, Mapping):
        raise CheckpointError("invalid_external_checkpoint")
    try:
        sequence = remote["sequence"]
        receipt_count = remote["receipt_count"]
        if isinstance(sequence, bool) or not isinstance(sequence, int) or sequence < 0:
            raise ValueError("invalid sequence")
        if isinstance(receipt_count, bool) or not isinstance(receipt_count, int):
            raise ValueError("invalid receipt count")
        if (
            remote.get("store_id") != store_id
            or remote.get("schema_version") != "burhan.receipt-checkpoint.v1"
            or receipt_count != sequence
            or not isinstance(remote.get("head_hash"), str)
            or len(remote["head_hash"]) != 64
            or any(ch not in "0123456789abcdef" for ch in remote["head_hash"])
            or not isinstance(remote.get("anchored_at"), str)
            or not remote["anchored_at"]
        ):
            raise ValueError("invalid checkpoint")
    except (KeyError, TypeError, ValueError) as exc:
        raise CheckpointError("invalid_external_checkpoint") from exc
    return remote


def ensure_external_checkpoint(store: Any, anchor: Any) -> dict[str, Any]:
    """Return only after an external read confirms the current local ledger head.

    The protocol is optimistic and process-safe:
    - Receipt writers do not wait behind a network-held SQLite transaction.
    - All publishers use the anchor's atomic sequence CAS.
    - CAS losers reload the current anchor and compare its head against the
      exact local prefix. A newer remote head is accepted only after a fresh
      local snapshot catches up and independently matches it.
    - HTTP success remains gated on an exact external read-back.

    No fixed sleep, debounce window, or weakened confirmation is used.
    """
    if anchor is None:
        raise CheckpointError("checkpoint_anchor_not_configured")

    try:
        for _attempt in range(_MAX_CAS_ATTEMPTS):
            identity_snapshot = store.audit_snapshot()
            store_id = identity_snapshot["store_id"]
            remote = anchor.load(store_id)
            # Refresh after the network read: receipts committed while the
            # anchor GET was in flight can join this checkpoint without any
            # artificial sleep or debounce window.
            snapshot = store.audit_snapshot()
            local_sequence = int(snapshot["sequence"])

            if remote is None:
                expected_sequence = None
                remote_sequence = None
            else:
                remote = _validated_remote(remote, store_id)
                remote_sequence = int(remote["sequence"])

                if remote_sequence > local_sequence:
                    # Another process may have advanced the shared ledger
                    # after our first snapshot. Refresh before classifying it
                    # as a rollback; the anchor must never be ahead of a
                    # stable local database snapshot.
                    snapshot = store.audit_snapshot()
                    local_sequence = int(snapshot["sequence"])
                    if remote_sequence > local_sequence:
                        raise CheckpointError("local_ledger_rollback_detected")
                    prefix = store.audit_snapshot(through_sequence=remote_sequence)
                    if prefix["head_hash"] != remote["head_hash"]:
                        raise CheckpointError("ledger_prefix_mismatch")
                    if remote_sequence == local_sequence:
                        return {
                            "status": "verified",
                            "store_id": store_id,
                            "sequence": local_sequence,
                            "head_hash": snapshot["head_hash"],
                            "anchored_at": remote["anchored_at"],
                            "commit_status": "externally_committed",
                        }
                    # The remote is a valid prefix; advance it to the latest
                    # local head below using its observed sequence as CAS.

                elif remote_sequence == local_sequence:
                    if remote["head_hash"] != snapshot["head_hash"]:
                        raise CheckpointError("ledger_content_mismatch")
                    return {
                        "status": "verified",
                        "store_id": store_id,
                        "sequence": local_sequence,
                        "head_hash": snapshot["head_hash"],
                        "anchored_at": remote["anchored_at"],
                        "commit_status": "externally_committed",
                    }

                prefix = store.audit_snapshot(through_sequence=remote_sequence)
                if prefix["head_hash"] != remote["head_hash"]:
                    raise CheckpointError("ledger_prefix_mismatch")
                expected_sequence = remote_sequence

            checkpoint = dict(snapshot)
            checkpoint["anchored_at"] = (
                datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            )
            try:
                anchor.publish(checkpoint, expected_sequence=expected_sequence)
            except CheckpointAnchorConflict:
                # Another process won the CAS. Re-read and prove that its
                # checkpoint is a prefix of this shared local ledger.
                continue

            # A successful POST response is not sufficient: read the anchor
            # back independently and compare the exact sequence and head.
            confirmed = anchor.load(store_id)
            if confirmed is None:
                continue
            confirmed = _validated_remote(confirmed, store_id)
            confirmed_sequence = int(confirmed["sequence"])
            if (
                confirmed_sequence == checkpoint["sequence"]
                and confirmed["head_hash"] == checkpoint["head_hash"]
            ):
                return {
                    "status": "verified",
                    "store_id": store_id,
                    "sequence": checkpoint["sequence"],
                    "head_hash": checkpoint["head_hash"],
                    "anchored_at": confirmed["anchored_at"],
                    "commit_status": "externally_committed",
                }
            # A concurrent publisher may have advanced beyond our snapshot.
            # Loop, refresh local state, and verify the newer head's prefix.
            if confirmed_sequence >= checkpoint["sequence"]:
                continue
            # A stale read after an acknowledged write is not confirmation.
            continue

        raise CheckpointError("checkpoint_concurrency_retry_exhausted")
    except CheckpointError:
        raise
    except Exception as exc:
        raise CheckpointError("checkpoint_anchor_unavailable") from exc

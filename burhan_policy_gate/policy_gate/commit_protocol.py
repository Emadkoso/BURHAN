"""Synchronous receipt commit protocol.

A decision is externally committed only after the receipt is durable locally
and the exact resulting ledger head is acknowledged by the independent anchor.
The SQLite write lock spans snapshot + anchor CAS, serializing writers across
processes that share the receipt database.
"""
from __future__ import annotations

import os
import time
from typing import Any, Mapping

from .checkpoint import CheckpointError, verify_checkpoint, publish_checkpoint


def ensure_external_checkpoint(store: Any, anchor: Any) -> dict[str, Any]:
    """Return only after the current local ledger head is externally confirmed.

    Failure is fail-closed. If the anchor is ahead, local state may have been
    rolled back and must not be acknowledged. If equal, the head hashes must
    match. If behind or absent, publish with the anchor's CAS contract and then
    independently read back the exact checkpoint.
    """
    if anchor is None:
        raise CheckpointError("checkpoint_anchor_not_configured")

    # An opt-in admission window lets concurrently arriving requests finish
    # their local append-only receipt transactions before one process anchors
    # the resulting shared ledger head. The SQLite reservation below remains
    # the serialization boundary; no caller is acknowledged until its own
    # receipt is included in the externally read-back head.
    raw_window = os.environ.get("BURHAN_CHECKPOINT_COALESCE_WINDOW_MS", "0")
    try:
        window_ms = int(raw_window)
    except (TypeError, ValueError) as exc:
        raise CheckpointError("invalid_checkpoint_coalesce_window") from exc
    if window_ms < 0 or window_ms > 250:
        raise CheckpointError("invalid_checkpoint_coalesce_window")
    if window_ms:
        time.sleep(window_ms / 1000.0)

    try:
        with store.anchor_commit_lock():
            snapshot = store.audit_snapshot()
            remote = anchor.load(snapshot["store_id"])

            if remote is not None:
                if not isinstance(remote, Mapping):
                    raise CheckpointError("invalid_external_checkpoint")
                try:
                    remote_sequence = remote["sequence"]
                    if isinstance(remote_sequence, bool):
                        raise ValueError("boolean sequence")
                    remote_sequence = int(remote_sequence)
                except (KeyError, TypeError, ValueError) as exc:
                    raise CheckpointError("invalid_external_checkpoint") from exc

                local_sequence = int(snapshot["sequence"])
                if (
                    remote_sequence < 0
                    or remote.get("store_id") != snapshot["store_id"]
                    or remote.get("schema_version") != snapshot["schema_version"]
                    or remote.get("receipt_count") != remote_sequence
                    or not isinstance(remote.get("head_hash"), str)
                    or len(remote["head_hash"]) != 64
                ):
                    raise CheckpointError("invalid_external_checkpoint")
                if remote_sequence > local_sequence:
                    raise CheckpointError("local_ledger_rollback_detected")
                # A lower sequence is safe to advance only when the current
                # local ledger has the exact anchored head as its prefix.
                # This prevents restoring an old backup, appending new rows,
                # and then overwriting the newer remote checkpoint with a fork.
                prefix = store.audit_snapshot(through_sequence=remote_sequence)
                if prefix["head_hash"] != remote.get("head_hash"):
                    raise CheckpointError("ledger_prefix_mismatch")
                if remote_sequence == local_sequence:
                    verified = verify_checkpoint(store, anchor)
                    return {
                        **verified,
                        "commit_status": "externally_committed",
                    }

            published = publish_checkpoint(store, anchor)
            verified = verify_checkpoint(store, anchor)
            if (
                verified["sequence"] != published["sequence"]
                or verified["head_hash"] != published["head_hash"]
            ):
                raise CheckpointError("checkpoint_confirmation_mismatch")
            return {
                **verified,
                "commit_status": "externally_committed",
            }
    except CheckpointError:
        raise
    except Exception as exc:
        raise CheckpointError("checkpoint_anchor_unavailable") from exc

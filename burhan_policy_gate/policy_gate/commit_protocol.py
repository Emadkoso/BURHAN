"""Synchronous receipt commit protocol.

A decision is externally committed only after the receipt is durable locally
and the exact resulting ledger head is acknowledged by the independent anchor.
The SQLite write lock spans snapshot + anchor CAS, serializing writers across
processes that share the receipt database.
"""
from __future__ import annotations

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
                if remote_sequence > local_sequence:
                    raise CheckpointError("local_ledger_rollback_detected")
                if remote_sequence == local_sequence:
                    if remote.get("head_hash") != snapshot["head_hash"]:
                        raise CheckpointError("same_sequence_checkpoint_conflict")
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

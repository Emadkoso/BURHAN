"""External anchoring contract for Policy Gate receipt-ledger snapshots.

No network or cloud anchor is bundled here. A production host must implement
CheckpointAnchor using storage outside the database's host and privilege domain.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Mapping, Optional, Protocol


class CheckpointError(RuntimeError):
    """Checkpoint verification or publication failed."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


class CheckpointAnchorConflict(CheckpointError):
    """The remote anchor rejected an atomic compare-and-set publication."""


class CheckpointAnchor(Protocol):
    """Trusted external store with atomic monotonic compare-and-set semantics.

    load() must authenticate its response. publish() must atomically reject
    sequence rollback and same-sequence/different-head replacement. The anchor
    must not share the SQLite file, host credentials, or operator trust boundary.
    """

    def load(self, store_id: str) -> Optional[Mapping[str, Any]]:
        ...

    def publish(
        self, checkpoint: Mapping[str, Any], *, expected_sequence: Optional[int]
    ) -> None:
        ...


def _load_anchor(anchor: CheckpointAnchor, store_id: str) -> Optional[Mapping[str, Any]]:
    try:
        return anchor.load(store_id)
    except CheckpointError:
        raise
    except Exception as exc:
        raise CheckpointError("checkpoint_anchor_unavailable") from exc


def publish_checkpoint(store: Any, anchor: CheckpointAnchor) -> dict[str, Any]:
    """Publish the current receipt-ledger head to an independent anchor."""
    snapshot = store.audit_snapshot()
    previous = _load_anchor(anchor, snapshot["store_id"])
    expected_sequence = None
    if previous is not None:
        try:
            expected_sequence = int(previous["sequence"])
        except (KeyError, TypeError, ValueError) as exc:
            raise CheckpointError("invalid_external_checkpoint") from exc
        if expected_sequence > snapshot["sequence"]:
            raise CheckpointError("local_ledger_rollback_detected")
        if (
            expected_sequence == snapshot["sequence"]
            and previous.get("head_hash") != snapshot["head_hash"]
        ):
            raise CheckpointError("same_sequence_checkpoint_conflict")

    checkpoint = dict(snapshot)
    checkpoint["anchored_at"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    try:
        anchor.publish(checkpoint, expected_sequence=expected_sequence)
    except CheckpointError:
        raise
    except Exception as exc:
        raise CheckpointError("checkpoint_anchor_unavailable") from exc
    return checkpoint


def verify_checkpoint(store: Any, anchor: CheckpointAnchor) -> dict[str, Any]:
    """Compare the local ledger to its latest trusted external checkpoint."""
    snapshot = store.audit_snapshot()
    checkpoint = _load_anchor(anchor, snapshot["store_id"])
    if checkpoint is None:
        raise CheckpointError("checkpoint_not_found")

    if checkpoint.get("store_id") != snapshot["store_id"]:
        raise CheckpointError("store_identity_mismatch")

    try:
        anchored_sequence = int(checkpoint.get("sequence", -1))
    except (TypeError, ValueError) as exc:
        raise CheckpointError("invalid_external_checkpoint") from exc
    local_sequence = int(snapshot["sequence"])
    if local_sequence < anchored_sequence:
        raise CheckpointError("tail_truncation_or_rollback_detected")
    if local_sequence > anchored_sequence:
        raise CheckpointError("checkpoint_stale")
    if checkpoint.get("head_hash") != snapshot["head_hash"]:
        raise CheckpointError("ledger_content_mismatch")

    return {
        "status": "verified",
        "store_id": snapshot["store_id"],
        "sequence": local_sequence,
        "head_hash": snapshot["head_hash"],
        "anchored_at": checkpoint.get("anchored_at"),
    }

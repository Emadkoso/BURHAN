"""External checkpoint contract and receipt-ledger tamper regressions."""
from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path
from typing import Any, Mapping, Optional

from policy_gate.checkpoint import (
    CheckpointError, publish_checkpoint, verify_checkpoint,
)
from policy_gate.store import ReceiptStore


class MemoryAnchor:
    """Test double only; not an external or production trust anchor."""

    def __init__(self):
        self.value = None

    def load(self, store_id: str) -> Optional[Mapping[str, Any]]:
        if self.value is None or self.value["store_id"] != store_id:
            return None
        return dict(self.value)

    def publish(self, checkpoint: Mapping[str, Any], *, expected_sequence: Optional[int]) -> None:
        current = self.value
        actual = None if current is None else int(current["sequence"])
        if actual != expected_sequence:
            raise RuntimeError("anchor_compare_and_set_failed")
        if current is not None:
            if int(checkpoint["sequence"]) < actual:
                raise RuntimeError("anchor_sequence_rollback")
            if (
                int(checkpoint["sequence"]) == actual
                and checkpoint["head_hash"] != current["head_hash"]
            ):
                raise RuntimeError("anchor_same_sequence_conflict")
        self.value = dict(checkpoint)


class UnavailableAnchor:
    def load(self, store_id: str) -> Optional[Mapping[str, Any]]:
        raise OSError("external checkpoint service unavailable")

    def publish(self, checkpoint: Mapping[str, Any], *, expected_sequence: Optional[int]) -> None:
        raise OSError("external checkpoint service unavailable")


class ExternalCheckpointTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.temp.name) / "receipts.sqlite3")
        self.store = ReceiptStore(self.db_path, b"checkpoint-test-secret-32-bytes!!")
        self.anchor = MemoryAnchor()

    def tearDown(self):
        self.temp.cleanup()

    def add_receipt(self, receipt_id: str) -> None:
        self.store.save({
            "receipt_id": receipt_id,
            "decision": "BLOCK",
            "policy_version": "refund-policy.v1",
            "created_at": "2026-12-29T00:00:00Z",
            "request_hash": "request-" + receipt_id,
            "udt_trace_json": "[]",
            "replay_status": "VERIFIED",
            "attestation_valid": True,
        })

    def test_checkpoint_verifies_unchanged_ledger(self):
        self.add_receipt("r-1")
        published = publish_checkpoint(self.store, self.anchor)
        verified = verify_checkpoint(self.store, self.anchor)
        self.assertEqual(verified["status"], "verified")
        self.assertEqual(verified["head_hash"], published["head_hash"])
        self.assertEqual(verified["sequence"], 1)

    def test_tail_truncation_is_detected(self):
        self.add_receipt("r-1")
        self.add_receipt("r-2")
        publish_checkpoint(self.store, self.anchor)
        with sqlite3.connect(self.db_path) as db:
            db.execute("DROP TRIGGER receipts_no_delete")
            db.execute("DELETE FROM receipts WHERE receipt_id = 'r-2'")
        with self.assertRaises(CheckpointError) as caught:
            verify_checkpoint(self.store, self.anchor)
        self.assertEqual(caught.exception.code, "tail_truncation_or_rollback_detected")

    def test_publication_refuses_local_rollback(self):
        self.add_receipt("r-1")
        self.add_receipt("r-2")
        publish_checkpoint(self.store, self.anchor)
        with sqlite3.connect(self.db_path) as db:
            db.execute("DROP TRIGGER receipts_no_delete")
            db.execute("DELETE FROM receipts WHERE receipt_id = 'r-2'")
        with self.assertRaises(CheckpointError) as caught:
            publish_checkpoint(self.store, self.anchor)
        self.assertEqual(caught.exception.code, "local_ledger_rollback_detected")

    def test_replacement_or_restore_under_new_store_identity_is_not_silently_accepted(self):
        self.add_receipt("r-1")
        publish_checkpoint(self.store, self.anchor)
        replacement_path = str(Path(self.temp.name) / "replacement.sqlite3")
        replacement = ReceiptStore(replacement_path, b"checkpoint-test-secret-32-bytes!!")
        with self.assertRaises(CheckpointError) as caught:
            verify_checkpoint(replacement, self.anchor)
        self.assertEqual(caught.exception.code, "checkpoint_not_found")

    def test_new_unanchored_receipt_marks_checkpoint_stale(self):
        self.add_receipt("r-1")
        publish_checkpoint(self.store, self.anchor)
        self.add_receipt("r-2")
        with self.assertRaises(CheckpointError) as caught:
            verify_checkpoint(self.store, self.anchor)
        self.assertEqual(caught.exception.code, "checkpoint_stale")

    def test_missing_anchor_fails_explicitly(self):
        with self.assertRaises(CheckpointError) as caught:
            verify_checkpoint(self.store, self.anchor)
        self.assertEqual(caught.exception.code, "checkpoint_not_found")

    def test_anchor_outage_fails_closed(self):
        with self.assertRaises(CheckpointError) as caught:
            verify_checkpoint(self.store, UnavailableAnchor())
        self.assertEqual(caught.exception.code, "checkpoint_anchor_unavailable")

    def test_anchor_publish_outage_fails_closed(self):
        with self.assertRaises(CheckpointError) as caught:
            publish_checkpoint(self.store, UnavailableAnchor())
        self.assertEqual(caught.exception.code, "checkpoint_anchor_unavailable")

    def test_same_sequence_content_replacement_is_detected(self):
        self.add_receipt("r-1")
        publish_checkpoint(self.store, self.anchor)
        with sqlite3.connect(self.db_path) as db:
            db.execute("DROP TRIGGER receipts_no_update")
            db.execute(
                "UPDATE receipts SET receipt_json = ? WHERE receipt_id = ?",
                ('{"receipt_id":"forged"}', "r-1"),
            )
        with self.assertRaises(CheckpointError) as caught:
            verify_checkpoint(self.store, self.anchor)
        self.assertEqual(caught.exception.code, "ledger_content_mismatch")


if __name__ == "__main__":
    unittest.main()

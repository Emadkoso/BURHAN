"""Multiprocess acceptance for opt-in checkpoint commit coalescing."""
from __future__ import annotations

import multiprocessing
import os
import tempfile
import unittest
from pathlib import Path

from policy_gate.commit_protocol import ensure_external_checkpoint
from policy_gate.store import ReceiptStore


SECRET = b"coalescing-test-secret-at-least-32-bytes"


class _SharedAnchor:
    """Process-safe CAS anchor test double; state is not stored in receipt DB."""

    def __init__(self, state, lock):
        self.state = state
        self.lock = lock

    def load(self, store_id):
        with self.lock:
            value = dict(self.state)
        if not value:
            return None
        if value.get("store_id") != store_id:
            raise AssertionError("unexpected store identity")
        return value

    def publish(self, checkpoint, *, expected_sequence):
        with self.lock:
            current = dict(self.state)
            actual = current.get("sequence") if current else None
            if actual != expected_sequence:
                raise RuntimeError("CAS conflict")
            if current and checkpoint["sequence"] <= actual:
                raise RuntimeError("non-monotonic checkpoint")
            self.state.clear()
            self.state.update(dict(checkpoint))


def _coalescing_worker(db_path, ready, release, results, anchor_state, anchor_lock, index):
    store = ReceiptStore(db_path, SECRET)
    anchor = _SharedAnchor(anchor_state, anchor_lock)
    ready.put(index)
    if not release.wait(10):
        results.put({"error": "release_timeout", "index": index})
        return
    receipt_id = "coalesce-%d" % index
    store.save({
        "receipt_id": receipt_id,
        "decision": "BLOCK",
        "policy_version": "test.v1",
        "created_at": "2026-01-01T00:00:00Z",
        "request_hash": "request-%d" % index,
        "udt_trace_json": "[]",
        "replay_status": "VERIFIED",
        "attestation_valid": True,
    })
    outcome = ensure_external_checkpoint(store, anchor)
    receipt = store.get(receipt_id)
    results.put({
        "index": index,
        "sequence": outcome["sequence"],
        "commit_status": outcome["commit_status"],
        "integrity_valid": receipt["integrity_valid"],
    })


class ConcurrentCheckpointCoalescingTests(unittest.TestCase):
    def test_two_four_and_eight_processes_share_one_confirmed_checkpoint(self):
        previous = os.environ.get("BURHAN_CHECKPOINT_COALESCE_WINDOW_MS")
        os.environ["BURHAN_CHECKPOINT_COALESCE_WINDOW_MS"] = "250"
        try:
            for process_count in (2, 4, 8):
                with self.subTest(processes=process_count), tempfile.TemporaryDirectory() as directory:
                    db_path = str(Path(directory) / "receipts.sqlite3")
                    ReceiptStore(db_path, SECRET)  # Initialize schema before workers start.
                    ctx = multiprocessing.get_context("fork")
                    with ctx.Manager() as manager:
                        anchor_state = manager.dict()
                        anchor_lock = manager.Lock()
                        ready = ctx.Queue()
                        release = ctx.Event()
                        results = ctx.Queue()
                        workers = [
                            ctx.Process(
                                target=_coalescing_worker,
                                args=(db_path, ready, release, results, anchor_state, anchor_lock, i),
                            )
                            for i in range(process_count)
                        ]
                        for worker in workers:
                            worker.start()
                        for _ in workers:
                            ready.get(timeout=15)
                        release.set()
                        outcomes = [results.get(timeout=20) for _ in workers]
                        for worker in workers:
                            worker.join(timeout=10)
                            self.assertEqual(worker.exitcode, 0)
                        self.assertTrue(all("error" not in item for item in outcomes), outcomes)
                        self.assertEqual(
                            {item["commit_status"] for item in outcomes},
                            {"externally_committed"},
                        )
                        self.assertTrue(all(item["integrity_valid"] for item in outcomes))
                        self.assertEqual(
                            {item["sequence"] for item in outcomes},
                            {process_count},
                        )
                        self.assertEqual(anchor_state["sequence"], process_count)
                        self.assertEqual(
                            len([item for item in outcomes if item["integrity_valid"]]),
                            process_count,
                        )
        finally:
            if previous is None:
                os.environ.pop("BURHAN_CHECKPOINT_COALESCE_WINDOW_MS", None)
            else:
                os.environ["BURHAN_CHECKPOINT_COALESCE_WINDOW_MS"] = previous

    def test_invalid_window_fails_closed_before_anchor_access(self):
        class NeverCalledAnchor:
            def load(self, store_id):
                raise AssertionError("anchor must not be accessed")

        with tempfile.TemporaryDirectory() as directory:
            store = ReceiptStore(str(Path(directory) / "receipts.sqlite3"), SECRET)
            previous = os.environ.get("BURHAN_CHECKPOINT_COALESCE_WINDOW_MS")
            os.environ["BURHAN_CHECKPOINT_COALESCE_WINDOW_MS"] = "251"
            try:
                with self.assertRaisesRegex(Exception, "invalid_checkpoint_coalesce_window"):
                    ensure_external_checkpoint(store, NeverCalledAnchor())
            finally:
                if previous is None:
                    os.environ.pop("BURHAN_CHECKPOINT_COALESCE_WINDOW_MS", None)
                else:
                    os.environ["BURHAN_CHECKPOINT_COALESCE_WINDOW_MS"] = previous


if __name__ == "__main__":
    unittest.main()

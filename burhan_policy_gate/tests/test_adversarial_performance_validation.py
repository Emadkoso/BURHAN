"""Adversarial async performance and commit-integrity validation.

The implementation under test is sourced from a7b72509c15f4554238320493fba109340988668; its commit_protocol.py blob is byte-identical on main.

Runs against a distinct SQLite anchor over authenticated loopback TLS. The
benchmark is deliberately repeated and reports dispersion; it is not a claim
about separately hosted production infrastructure.
"""
from __future__ import annotations

import asyncio
import hashlib
import os
import shutil
import sqlite3
import ssl
import statistics
import subprocess
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from policy_gate.checkpoint import (
    CheckpointAnchorConflict,
    CheckpointError,
    publish_checkpoint,
    verify_checkpoint,
)
from policy_gate.checkpoint_service import CheckpointRepository, make_handler
from policy_gate.commit_protocol import ensure_external_checkpoint
from policy_gate.https_anchor import HTTPSCheckpointAnchor
from policy_gate.store import ReceiptStore


TOKEN = "adversarial-validation-token-" + "v" * 40
SECRET = b"adversarial-validation-receipt-secret-32-bytes"
TENANT = "adversarial-tenant"
REPEATS = 3


def _pct(values, p):
    ordered = sorted(values)
    return ordered[max(0, min(len(ordered) - 1, int((p / 100.0) * len(ordered) + 0.999999) - 1))]


def _legacy_commit(store, anchor):
    """Frozen pre-optimistic behavior: hold SQLite write lock across HTTPS."""
    with store.anchor_commit_lock():
        snapshot = store.audit_snapshot()
        remote = anchor.load(snapshot["store_id"])
        if remote is not None:
            seq = int(remote["sequence"])
            if seq > snapshot["sequence"]:
                raise CheckpointError("local_ledger_rollback_detected")
            prefix = store.audit_snapshot(through_sequence=seq)
            if prefix["head_hash"] != remote["head_hash"]:
                raise CheckpointError("ledger_prefix_mismatch")
            if seq == snapshot["sequence"]:
                return verify_checkpoint(store, anchor)
        published = publish_checkpoint(store, anchor)
        confirmed = verify_checkpoint(store, anchor)
        if (confirmed["sequence"], confirmed["head_hash"]) != (
            published["sequence"], published["head_hash"]
        ):
            raise CheckpointError("checkpoint_confirmation_mismatch")
        return confirmed


def _receipt(i, round_no):
    request_hash = hashlib.sha256(("request-%d-%d" % (round_no, i)).encode()).hexdigest()
    return {
        "receipt_id": "r-%d-%d" % (round_no, i),
        "decision": "BLOCK",
        "policy_version": "refund-policy.adversarial",
        "created_at": "2026-12-29T00:00:00Z",
        "request_hash": request_hash,
        "udt_trace_json": "[]",
        "replay_status": "VERIFIED",
        "attestation_valid": True,
    }


class AdversarialPerformanceValidation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        openssl = shutil.which("openssl")
        if not openssl:
            raise unittest.SkipTest("openssl is required for TLS adversarial validation")
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        cls.cert, cls.key = root / "ca.pem", root / "key.pem"
        subprocess.run([
            openssl, "req", "-x509", "-newkey", "rsa:2048", "-nodes",
            "-keyout", str(cls.key), "-out", str(cls.cert), "-days", "1",
            "-subj", "/CN=127.0.0.1",
            "-addext", "subjectAltName=IP:127.0.0.1",
            "-addext", "basicConstraints=critical,CA:TRUE",
        ], check=True, capture_output=True, text=True)
        cls.anchor_db = str(root / "anchor.sqlite3")
        cls.repo = CheckpointRepository(cls.anchor_db)
        base = make_handler(cls.repo, {TENANT: TOKEN})

        class JitterHandler(base):
            counter = 0
            lock = threading.Lock()

            def _delay(self):
                with self.lock:
                    type(self).counter += 1
                    n = type(self).counter
                # Deterministic latency variance, bounded to 0-35 ms.
                time.sleep(((n * 17) % 36) / 1000.0)

            def do_GET(self):
                self._delay()
                super().do_GET()

            def do_POST(self):
                self._delay()
                super().do_POST()

        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), JitterHandler)
        cls.server.daemon_threads = True
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(str(cls.cert), str(cls.key))
        cls.server.socket = ctx.wrap_socket(cls.server.socket, server_side=True)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.endpoint = "https://127.0.0.1:%d" % cls.server.server_port
        cls.env = patch.dict(os.environ, {"SSL_CERT_FILE": str(cls.cert)})
        cls.env.start()

    @classmethod
    def tearDownClass(cls):
        cls.env.stop()
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=3)
        cls.tmp.cleanup()

    def _batch(self, n, mode, repeat):
        db_path = str(Path(self.tmp.name) / ("%s-%d-%d.sqlite3" % (mode, n, repeat)))
        store = ReceiptStore(db_path, SECRET)
        anchor = HTTPSCheckpointAnchor(self.endpoint, TOKEN, timeout=8.0)
        barrier = threading.Barrier(n)

        def operation(index):
            worker_store = ReceiptStore(db_path, SECRET)
            worker_anchor = HTTPSCheckpointAnchor(self.endpoint, TOKEN, timeout=8.0)
            barrier.wait(timeout=10)
            started_at = time.perf_counter()
            worker_store.save(_receipt(index, repeat))
            result = (_legacy_commit if mode == "legacy" else ensure_external_checkpoint)(worker_store, worker_anchor)
            return (time.perf_counter() - started_at) * 1000.0, result

        async def run_all():
            loop = asyncio.get_running_loop()
            with ThreadPoolExecutor(max_workers=n) as pool:
                return await asyncio.gather(*[
                    loop.run_in_executor(pool, operation, i) for i in range(n)
                ])

        started = time.perf_counter()
        outcomes = asyncio.run(run_all())
        wall = time.perf_counter() - started
        latencies = [item[0] for item in outcomes]
        results = [item[1] for item in outcomes]
        self.assertEqual(len(results), n)
        snapshot = store.audit_snapshot()
        self.assertEqual(snapshot["sequence"], n)
        for item in results:
            self.assertEqual(item.get("commit_status", "externally_committed"), "externally_committed")
        with sqlite3.connect(self.anchor_db) as db:
            publishes = db.execute(
                "SELECT COUNT(*) FROM checkpoint_history WHERE tenant=? AND store_id=?",
                (TENANT, snapshot["store_id"]),
            ).fetchone()[0]
        self.assertGreaterEqual(publishes, 1)
        self.assertLessEqual(publishes, n)
        for i in range(n):
            receipt = store.get("r-%d-%d" % (repeat, i))
            self.assertIsNotNone(receipt)
            self.assertTrue(receipt["integrity_valid"], "every persisted receipt signature must verify")
        remote = anchor.load(snapshot["store_id"])
        self.assertEqual((remote["sequence"], remote["head_hash"]), (snapshot["sequence"], snapshot["head_hash"]))
        return {
            "wall_ms": wall * 1000.0, "throughput": n / wall, "publishes": publishes,
            "p50_ms": _pct(latencies, 50), "p95_ms": _pct(latencies, 95),
            "p99_ms": _pct(latencies, 99),
        }

    def test_repeated_async_batches_report_dispersion_and_preserve_coalescing(self):
        rows = []
        for n in (2, 4, 8):
            for repeat in range(REPEATS):
                baseline = self._batch(n, "legacy", repeat)
                optimized = self._batch(n, "optimistic", repeat)
                rows.append((n, repeat, baseline, optimized))
        for n in (2, 4, 8):
            subset = [r for r in rows if r[0] == n]
            before = [r[2]["wall_ms"] for r in subset]
            after = [r[3]["wall_ms"] for r in subset]
            before_rate = [r[2]["throughput"] for r in subset]
            after_rate = [r[3]["throughput"] for r in subset]
            print(
                "ADVERSARIAL_ASYNC n=%d repeats=%d "
                "legacy_wall_ms[min/median/max]=%.3f/%.3f/%.3f "
                "optimistic_wall_ms[min/median/max]=%.3f/%.3f/%.3f "
                "legacy_req_s[min/median/max]=%.3f/%.3f/%.3f "
                "optimistic_req_s[min/median/max]=%.3f/%.3f/%.3f "
                "legacy_p50/p95/p99_median=%.2f/%.2f/%.2f "
                "optimistic_p50/p95/p99_median=%.2f/%.2f/%.2f "
                "publishes_legacy/optimistic=%d/%d"
                % (n, REPEATS, min(before), statistics.median(before), max(before),
                   min(after), statistics.median(after), max(after),
                   min(before_rate), statistics.median(before_rate), max(before_rate),
                   min(after_rate), statistics.median(after_rate), max(after_rate),
                   statistics.median([r[2]["p50_ms"] for r in subset]),
                   statistics.median([r[2]["p95_ms"] for r in subset]),
                   statistics.median([r[2]["p99_ms"] for r in subset]),
                   statistics.median([r[3]["p50_ms"] for r in subset]),
                   statistics.median([r[3]["p95_ms"] for r in subset]),
                   statistics.median([r[3]["p99_ms"] for r in subset]),
                   sum(r[2]["publishes"] for r in subset),
                   sum(r[3]["publishes"] for r in subset))
            )
            for _, repeat, baseline_row, optimistic_row in subset:
                print(
                    "ADVERSARIAL_ASYNC_REPEAT n=%d repeat=%d "
                    "legacy_p50/p95/p99=%.3f/%.3f/%.3f "
                    "optimistic_p50/p95/p99=%.3f/%.3f/%.3f "
                    "legacy_wall_ms=%.3f optimistic_wall_ms=%.3f "
                    "legacy_req_s=%.3f optimistic_req_s=%.3f "
                    "legacy_publish=%d optimistic_publish=%d"
                    % (n, repeat,
                       baseline_row["p50_ms"], baseline_row["p95_ms"], baseline_row["p99_ms"],
                       optimistic_row["p50_ms"], optimistic_row["p95_ms"], optimistic_row["p99_ms"],
                       baseline_row["wall_ms"], optimistic_row["wall_ms"],
                       baseline_row["throughput"], optimistic_row["throughput"],
                       baseline_row["publishes"], optimistic_row["publishes"])
                )
            # Strict, per-repeat assertions: no averaging away a regression.
            for row in subset:
                self.assertLess(row[3]["wall_ms"], row[2]["wall_ms"])
                self.assertLess(row[3]["p95_ms"], row[2]["p95_ms"])
                self.assertGreater(row[3]["throughput"], row[2]["throughput"])
                self.assertLess(row[3]["publishes"], row[2]["publishes"])

    def test_repeated_cas_conflicts_retry_and_restart_recovery(self):
        db_path = str(Path(self.tmp.name) / "cas-restart.sqlite3")
        store = ReceiptStore(db_path, SECRET)
        store.save(_receipt(1, 90))
        anchor = HTTPSCheckpointAnchor(self.endpoint, TOKEN, timeout=8.0)
        original_publish = anchor.publish
        conflicts = {"left": 4}

        def conflict_then_publish(checkpoint, *, expected_sequence):
            if conflicts["left"]:
                conflicts["left"] -= 1
                from policy_gate.checkpoint import CheckpointAnchorConflict
                raise CheckpointAnchorConflict("checkpoint_anchor_conflict")
            return original_publish(checkpoint, expected_sequence=expected_sequence)

        with patch.object(anchor, "publish", side_effect=conflict_then_publish):
            result = ensure_external_checkpoint(store, anchor)
        self.assertEqual(result["commit_status"], "externally_committed")
        self.assertEqual(conflicts["left"], 0)
        store = ReceiptStore(db_path, SECRET)  # simulate process restart
        recovered = ensure_external_checkpoint(store, HTTPSCheckpointAnchor(self.endpoint, TOKEN, timeout=8.0))
        self.assertEqual(recovered["sequence"], 1)
        self.assertEqual(verify_checkpoint(store, anchor)["status"], "verified")

    def test_https_outage_before_post_during_ack_and_readback_fails_closed(self):
        db_path = str(Path(self.tmp.name) / "outage.sqlite3")
        store = ReceiptStore(db_path, SECRET)
        store.save(_receipt(2, 91))
        anchor = HTTPSCheckpointAnchor(self.endpoint, TOKEN, timeout=2.0)
        original_load, original_publish = anchor.load, anchor.publish

        with patch.object(anchor, "load", side_effect=OSError("outage before CAS")):
            with self.assertRaises(CheckpointError):
                ensure_external_checkpoint(store, anchor)

        def publish_loses_ack(checkpoint, *, expected_sequence):
            original_publish(checkpoint, expected_sequence=expected_sequence)
            raise OSError("connection dropped after CAS commit")

        with patch.object(anchor, "publish", side_effect=publish_loses_ack):
            with self.assertRaises(CheckpointError):
                ensure_external_checkpoint(store, anchor)
        # Recovery after ambiguous acknowledgement must read the durable head.
        self.assertEqual(ensure_external_checkpoint(store, anchor)["sequence"], 1)

        # A POST acknowledgement alone is insufficient: hide read-back.
        with patch.object(anchor, "load", side_effect=[None, None] * 16):
            with self.assertRaises(CheckpointError):
                ensure_external_checkpoint(store, anchor)

    def test_checkpoint_sequence_and_receipt_chain_survive_anchor_restart(self):
        db_path = str(Path(self.tmp.name) / "restart-receipts.sqlite3")
        store = ReceiptStore(db_path, SECRET)
        for i in range(3):
            store.save(_receipt(i, 92))
        anchor = HTTPSCheckpointAnchor(self.endpoint, TOKEN, timeout=8.0)
        result = ensure_external_checkpoint(store, anchor)
        self.assertEqual(result["sequence"], 3)
        snapshot = store.audit_snapshot()
        self.assertEqual(snapshot["receipt_count"], 3)
        for i in range(3):
            self.assertTrue(store.get("r-92-%d" % i)["integrity_valid"])
        # The service object is restarted against the same independent SQLite file.
        cls = type(self)
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=3)
        base = make_handler(cls.repo, {TENANT: TOKEN})
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), base)
        cls.endpoint = "https://127.0.0.1:%d" % cls.server.server_port
        cls.server.daemon_threads = True
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(str(cls.cert), str(cls.key))
        cls.server.socket = ctx.wrap_socket(cls.server.socket, server_side=True)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        restarted = HTTPSCheckpointAnchor(cls.endpoint, TOKEN, timeout=8.0)
        remote = restarted.load(snapshot["store_id"])
        self.assertEqual((remote["sequence"], remote["head_hash"]), (3, snapshot["head_hash"]))


if __name__ == "__main__":
    unittest.main()

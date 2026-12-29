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
from concurrent.futures import CancelledError, ThreadPoolExecutor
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
REPEATS = 10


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

        cls.handler_class = JitterHandler
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), cls.handler_class)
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
        # Each sample starts from the same deterministic jitter sequence.
        handler_class = self.server.RequestHandlerClass
        if hasattr(handler_class, "counter") and hasattr(handler_class, "lock"):
            with handler_class.lock:
                handler_class.counter = 0
        db_path = str(Path(self.tmp.name) / ("%s-%d-%d.sqlite3" % (mode, n, repeat)))
        store = ReceiptStore(db_path, SECRET)
        anchor = HTTPSCheckpointAnchor(self.endpoint, TOKEN, timeout=8.0)
        barrier = threading.Barrier(n)

        def operation(index):
            worker_store = ReceiptStore(db_path, SECRET)
            worker_anchor = HTTPSCheckpointAnchor(self.endpoint, TOKEN, timeout=8.0)
            barrier.wait(timeout=10)
            started_at = time.perf_counter_ns()
            worker_store.save(_receipt(index, repeat))
            result = (_legacy_commit if mode == "legacy" else ensure_external_checkpoint)(worker_store, worker_anchor)
            return (time.perf_counter_ns() - started_at) / 1000000.0, result

        async def run_all():
            loop = asyncio.get_running_loop()
            with ThreadPoolExecutor(max_workers=n) as pool:
                return await asyncio.gather(*[
                    loop.run_in_executor(pool, operation, i) for i in range(n)
                ])

        started = time.perf_counter_ns()
        outcomes = asyncio.run(run_all())
        wall = (time.perf_counter_ns() - started) / 1000000000.0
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

    def test_deterministic_concurrent_writers_coalesce_after_blocked_anchor_read(self):
        for round_no in range(5):
            with self.subTest(round=round_no):
                self._assert_deterministic_coalescing_round(round_no)

    def _assert_deterministic_coalescing_round(self, round_no):
        """All receipts are durable before any anchor read can complete."""
        n = 4
        db_path = str(Path(self.tmp.name) / ("deterministic-coalescing-%d.sqlite3" % round_no))
        store = ReceiptStore(db_path, SECRET)
        first_anchor = HTTPSCheckpointAnchor(self.endpoint, TOKEN, timeout=8.0)
        other_anchor = HTTPSCheckpointAnchor(self.endpoint, TOKEN, timeout=8.0)
        load_entered = threading.Event()
        release_first_load = threading.Event()
        release_other_writers = threading.Event()
        other_saved = [threading.Event() for _ in range(n - 1)]
        original_load = first_anchor.load

        def blocked_first_load(store_id):
            load_entered.set()
            if not release_first_load.wait(timeout=10):
                raise TimeoutError("deterministic anchor-read release timed out")
            return original_load(store_id)

        def operation(index):
            worker_store = ReceiptStore(db_path, SECRET)
            worker_store.save(_receipt(index, 93 + round_no))
            if index == 0:
                return ensure_external_checkpoint(worker_store, first_anchor)
            other_saved[index - 1].set()
            if not release_other_writers.wait(timeout=10):
                raise TimeoutError("deterministic writer release timed out")
            return ensure_external_checkpoint(worker_store, other_anchor)

        with patch.object(first_anchor, "load", side_effect=blocked_first_load):
            with ThreadPoolExecutor(max_workers=n) as pool:
                first = pool.submit(operation, 0)
                self.assertTrue(load_entered.wait(timeout=10), "first writer never reached the blocked anchor read")
                others = [pool.submit(operation, i) for i in range(1, n)]
                try:
                    for saved in other_saved:
                        self.assertTrue(saved.wait(timeout=10), "a concurrent receipt was not persisted before release")
                finally:
                    release_first_load.set()
                    release_other_writers.set()
                results = [first.result(timeout=20)] + [future.result(timeout=20) for future in others]

        snapshot = store.audit_snapshot()
        self.assertEqual(snapshot["sequence"], n)
        for index in range(n):
            receipt = store.get("r-%d-%d" % (93 + round_no, index))
            self.assertIsNotNone(receipt)
            self.assertTrue(receipt["integrity_valid"])
        self.assertTrue(all(item["sequence"] == n for item in results))
        with sqlite3.connect(self.anchor_db) as db:
            publishes = db.execute(
                "SELECT COUNT(*) FROM checkpoint_history WHERE tenant=? AND store_id=?",
                (TENANT, snapshot["store_id"]),
            ).fetchone()[0]
        self.assertEqual(publishes, 1, "one stable concurrent batch must produce exactly one external publish")
        remote = other_anchor.load(snapshot["store_id"])
        self.assertEqual((remote["sequence"], remote["head_hash"]), (n, snapshot["head_hash"]))
        print("DETERMINISTIC_COALESCING round=%d receipts=%d publishes=%d" % (round_no, n, publishes))

    def test_cancelled_anchor_operation_fails_closed_and_retry_preserves_receipt(self):
        db_path = str(Path(self.tmp.name) / "cancelled-anchor-operation.sqlite3")
        store = ReceiptStore(db_path, SECRET)
        store.save(_receipt(0, 94))
        anchor = HTTPSCheckpointAnchor(self.endpoint, TOKEN, timeout=8.0)
        with patch.object(anchor, "load", side_effect=CancelledError("anchor request cancelled")):
            with self.assertRaises(CheckpointError):
                ensure_external_checkpoint(store, anchor)
        receipt = store.get("r-94-0")
        self.assertIsNotNone(receipt)
        self.assertTrue(receipt["integrity_valid"])
        recovered = ensure_external_checkpoint(store, anchor)
        self.assertEqual(recovered["sequence"], 1)
        self.assertEqual(verify_checkpoint(store, anchor)["status"], "verified")

    def test_repeated_async_batches_report_dispersion_and_preserve_coalescing(self):
        """Paired, order-balanced benchmark; correctness is asserted separately above."""
        rows = []
        for n in (2, 4, 8):
            # Warm both paths once; warm-up samples are deliberately excluded.
            self._batch(n, "legacy", -1)
            self._batch(n, "optimistic", -1)
            for repeat in range(REPEATS):
                order = ("legacy", "optimistic") if repeat % 2 == 0 else ("optimistic", "legacy")
                measured = {}
                for mode in order:
                    measured[mode] = self._batch(n, mode, repeat)
                rows.append((n, repeat, measured["legacy"], measured["optimistic"]))

        for n in (2, 4, 8):
            subset = [row for row in rows if row[0] == n]
            wall_ratios = [row[3]["wall_ms"] / row[2]["wall_ms"] for row in subset]
            p95_ratios = [row[3]["p95_ms"] / row[2]["p95_ms"] for row in subset]
            wins = sum(1 for ratio in wall_ratios if ratio < 1.0)
            legacy_wall = [row[2]["wall_ms"] for row in subset]
            optimistic_wall = [row[3]["wall_ms"] for row in subset]
            legacy_p50 = [row[2]["p50_ms"] for row in subset]
            optimistic_p50 = [row[3]["p50_ms"] for row in subset]
            legacy_p95 = [row[2]["p95_ms"] for row in subset]
            optimistic_p95 = [row[3]["p95_ms"] for row in subset]
            legacy_p99 = [row[2]["p99_ms"] for row in subset]
            optimistic_p99 = [row[3]["p99_ms"] for row in subset]
            legacy_rate = [row[2]["throughput"] for row in subset]
            optimistic_rate = [row[3]["throughput"] for row in subset]
            legacy_publish = sum(row[2]["publishes"] for row in subset)
            optimistic_publish = sum(row[3]["publishes"] for row in subset)
            print(
                "ADVERSARIAL_ASYNC_SUMMARY n=%d repeats=%d wins=%d/%d "
                "legacy_wall_ms[min/median/max/stdev]=%.3f/%.3f/%.3f/%.3f "
                "optimistic_wall_ms[min/median/max/stdev]=%.3f/%.3f/%.3f/%.3f "
                "paired_wall_ratio_median=%.4f paired_p95_ratio_median=%.4f "
                "legacy_p50/p95/p99_median=%.3f/%.3f/%.3f "
                "optimistic_p50/p95/p99_median=%.3f/%.3f/%.3f "
                "legacy/optimistic_req_s_median=%.3f/%.3f publishes_legacy/optimistic=%d/%d"
                % (
                    n, REPEATS, wins, REPEATS,
                    min(legacy_wall), statistics.median(legacy_wall), max(legacy_wall), statistics.pstdev(legacy_wall),
                    min(optimistic_wall), statistics.median(optimistic_wall), max(optimistic_wall), statistics.pstdev(optimistic_wall),
                    statistics.median(wall_ratios), statistics.median(p95_ratios),
                    statistics.median(legacy_p50), statistics.median(legacy_p95), statistics.median(legacy_p99),
                    statistics.median(optimistic_p50), statistics.median(optimistic_p95), statistics.median(optimistic_p99),
                    statistics.median(legacy_rate), statistics.median(optimistic_rate),
                    legacy_publish, optimistic_publish,
                )
            )
            for _, repeat, baseline_row, optimistic_row in subset:
                print(
                    "ADVERSARIAL_ASYNC_RAW n=%d repeat=%d order=%s "
                    "legacy_wall_ms=%.3f optimistic_wall_ms=%.3f "
                    "legacy_req_s=%.3f optimistic_req_s=%.3f "
                    "legacy_p50/p95/p99=%.3f/%.3f/%.3f "
                    "optimistic_p50/p95/p99=%.3f/%.3f/%.3f "
                    "legacy_publish=%d optimistic_publish=%d paired_wall_ratio=%.4f"
                    % (
                        n, repeat, "legacy-first" if repeat % 2 == 0 else "optimistic-first",
                        baseline_row["wall_ms"], optimistic_row["wall_ms"],
                        baseline_row["throughput"], optimistic_row["throughput"],
                        baseline_row["p50_ms"], baseline_row["p95_ms"], baseline_row["p99_ms"],
                        optimistic_row["p50_ms"], optimistic_row["p95_ms"], optimistic_row["p99_ms"],
                        baseline_row["publishes"], optimistic_row["publishes"],
                        optimistic_row["wall_ms"] / baseline_row["wall_ms"],
                    )
                )

            # Predeclared paired acceptance: an exact one-sided sign-test threshold
            # (9/10 wins, p=0.0107 under equal odds; Bonferroni-adjusted across
            # three concurrency levels, p<0.033), >=5% median wall-time gain,
            # and no >5% median p95-latency regression. Individual noisy samples
            # remain visible and are never deleted or required to all be wins.
            self.assertGreaterEqual(wins, 9, "optimistic path did not win at least 9 of 10 paired runs")
            self.assertLess(statistics.median(wall_ratios), 0.95, "median paired wall-time gain was below 5%")
            self.assertLessEqual(statistics.median(p95_ratios), 1.05, "median p95 latency regressed by more than 5%")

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
        # Reuse the original jitter-enabled handler so benchmark behavior
        # does not depend on whether this restart test ran before the benchmark.
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), cls.handler_class)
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

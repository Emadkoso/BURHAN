"""Multiprocess optimistic coalescing against a separate SQLite HTTPS anchor.

The benchmark deliberately adds service-side latency to the loopback TLS
reference service. It does not sleep in the commit algorithm. The delay models
network/service time and gives concurrently arriving receipt writers a chance
to overlap while an anchor read is in flight.
"""
from __future__ import annotations

import hashlib
import multiprocessing
import os
import shutil
import sqlite3
import ssl
import subprocess
import tempfile
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from policy_gate.checkpoint import (
    CheckpointError,
    publish_checkpoint,
    verify_checkpoint,
)
from policy_gate.checkpoint_service import CheckpointRepository, make_handler
from policy_gate.commit_protocol import ensure_external_checkpoint
from policy_gate.https_anchor import HTTPSCheckpointAnchor
from policy_gate.store import ReceiptStore


TOKEN = "optimistic-coalescing-test-token-" + "z" * 40
SECRET = b"optimistic-coalescing-receipt-secret-32-bytes-minimum"
TENANT = "tenant-a"


def _legacy_serial_commit(store, anchor, lock_acquired=None):
    """Frozen baseline matching the pre-redesign network-held SQLite lock."""
    with store.anchor_commit_lock():
        if lock_acquired is not None:
            lock_acquired.set()
        snapshot = store.audit_snapshot()
        remote = anchor.load(snapshot["store_id"])
        if remote is not None:
            remote_sequence = int(remote["sequence"])
            local_sequence = int(snapshot["sequence"])
            if remote_sequence > local_sequence:
                raise CheckpointError("local_ledger_rollback_detected")
            prefix = store.audit_snapshot(through_sequence=remote_sequence)
            if prefix["head_hash"] != remote.get("head_hash"):
                raise CheckpointError("ledger_prefix_mismatch")
            if remote_sequence == local_sequence:
                return verify_checkpoint(store, anchor)
        published = publish_checkpoint(store, anchor)
        verified = verify_checkpoint(store, anchor)
        if (
            verified["sequence"] != published["sequence"]
            or verified["head_hash"] != published["head_hash"]
        ):
            raise CheckpointError("checkpoint_confirmation_mismatch")
        return verified


def _commit_worker(
    db_path, endpoint, cert_path, index, count, barrier, baseline_lock_acquired, output, mode
):
    os.environ["SSL_CERT_FILE"] = cert_path
    store = ReceiptStore(db_path, SECRET)
    barrier.wait(timeout=15)
    if mode == "legacy" and index != 0:
        if not baseline_lock_acquired.wait(timeout=15):
            raise RuntimeError("legacy baseline leader did not acquire the SQLite reservation")
    started_at = time.perf_counter()
    receipt_id = "concurrent-receipt-%d" % index
    key_hash = hashlib.sha256(("key-%d" % index).encode()).hexdigest()
    request_hash = hashlib.sha256(("request-%d" % index).encode()).hexdigest()
    receipt = store.save_idempotent(
        {
            "receipt_id": receipt_id,
            "decision": "BLOCK",
            "policy_version": "refund-policy.test",
            "created_at": "2026-12-29T00:00:%02dZ" % index,
            "request_hash": request_hash,
            "udt_trace_json": "[]",
            "replay_status": "VERIFIED",
            "attestation_valid": True,
        },
        key_hash=key_hash,
        request_hash=request_hash,
    )
    anchor = HTTPSCheckpointAnchor(endpoint, TOKEN, timeout=5.0)
    if mode == "legacy":
        result = _legacy_serial_commit(
            store, anchor, baseline_lock_acquired if index == 0 else None
        )
    else:
        result = ensure_external_checkpoint(store, anchor)
    finished_at = time.perf_counter()
    elapsed_ms = (finished_at - started_at) * 1000.0
    verified_receipt = store.get(receipt_id)
    output.put(
        {
            "index": index,
            "elapsed_ms": elapsed_ms,
            "started_at": started_at,
            "finished_at": finished_at,
            "receipt_valid": bool(verified_receipt and verified_receipt["integrity_valid"]),
            "receipt_id": receipt["receipt_id"],
            "commit_status": result.get("commit_status", "externally_committed"),
            "sequence": result["sequence"],
        }
    )


class OptimisticCheckpointCoalescingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        openssl = shutil.which("openssl")
        if not openssl:
            raise unittest.SkipTest("openssl is required for the live TLS acceptance test")
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        cls.cert = root / "server-cert.pem"
        cls.key = root / "server-key.pem"
        subprocess.run(
            [
                openssl, "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                "-keyout", str(cls.key), "-out", str(cls.cert), "-days", "1",
                "-subj", "/CN=127.0.0.1",
                "-addext", "subjectAltName=IP:127.0.0.1",
                "-addext", "basicConstraints=critical,CA:TRUE",
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        cls.anchor_db = str(root / "independent-anchor.sqlite3")
        repository = CheckpointRepository(cls.anchor_db)
        base_handler = make_handler(repository, {TENANT: TOKEN})

        class LatencyHandler(base_handler):
            def do_GET(self):
                time.sleep(0.025)
                super().do_GET()

            def do_POST(self):
                time.sleep(0.025)
                super().do_POST()

        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), LatencyHandler)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(str(cls.cert), str(cls.key))
        cls.server.socket = context.wrap_socket(cls.server.socket, server_side=True)
        cls.server.daemon_threads = True
        cls.server_thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.server_thread.start()
        cls.endpoint = "https://127.0.0.1:%d" % cls.server.server_port
        cls.env_patch = patch.dict(os.environ, {"SSL_CERT_FILE": str(cls.cert)})
        cls.env_patch.start()

    @classmethod
    def tearDownClass(cls):
        cls.env_patch.stop()
        cls.server.shutdown()
        cls.server.server_close()
        cls.server_thread.join(timeout=3)
        cls.tmp.cleanup()

    @staticmethod
    def _percentile(values, percentile):
        ordered = sorted(values)
        index = max(0, min(len(ordered) - 1, int((percentile / 100.0) * len(ordered) + 0.999999) - 1))
        return ordered[index]

    def _run_batch(self, process_count, mode):
        root = Path(self.tmp.name)
        db_path = str(root / ("%s-%d-receipts.sqlite3" % (mode, process_count)))
        store = ReceiptStore(db_path, SECRET)
        store_id = store.audit_snapshot()["store_id"]
        ctx = multiprocessing.get_context("spawn")
        barrier = ctx.Barrier(process_count)
        baseline_lock_acquired = ctx.Event()
        output = ctx.Queue()
        workers = [
            ctx.Process(
                target=_commit_worker,
                args=(
                    db_path, self.endpoint, str(self.cert), i, process_count,
                    barrier, baseline_lock_acquired, output, mode,
                ),
            )
            for i in range(process_count)
        ]
        started = time.perf_counter()
        for worker in workers:
            worker.start()
        outcomes = [output.get(timeout=45) for _ in workers]
        for worker in workers:
            worker.join(timeout=10)
            self.assertEqual(worker.exitcode, 0)
        process_wall_seconds = time.perf_counter() - started
        measured_wall_seconds = (
            max(item["finished_at"] for item in outcomes)
            - min(item["started_at"] for item in outcomes)
        )
        self.assertGreater(measured_wall_seconds, 0.0)
        self.assertEqual(len(outcomes), process_count)
        self.assertTrue(all(item["receipt_valid"] for item in outcomes))
        self.assertTrue(all(item["commit_status"] == "externally_committed" for item in outcomes))
        self.assertEqual(len({item["receipt_id"] for item in outcomes}), process_count)
        with sqlite3.connect(self.anchor_db) as db:
            publish_count = db.execute(
                "SELECT COUNT(*) FROM checkpoint_history WHERE tenant=? AND store_id=?",
                (TENANT, store_id),
            ).fetchone()[0]
        latencies = [item["elapsed_ms"] for item in outcomes]
        metrics = {
            "processes": process_count,
            "mode": mode,
            "p50_ms": self._percentile(latencies, 50),
            "p95_ms": self._percentile(latencies, 95),
            "p99_ms": self._percentile(latencies, 99),
            "throughput_req_s": process_count / measured_wall_seconds,
            "process_wall_seconds": process_wall_seconds,
            "successful_anchor_publications": publish_count,
        }
        return metrics

    def test_optimistic_protocol_preserves_integrity_under_real_tls_concurrency(self):
        for process_count in (2, 4, 8):
            with self.subTest(processes=process_count):
                baseline = self._run_batch(process_count, "legacy")
                optimized = self._run_batch(process_count, "optimistic")
                print(
                    "optimistic checkpoint benchmark: n=%d "
                    "baseline_p50=%.3f baseline_p95=%.3f baseline_p99=%.3f "
                    "optimistic_p50=%.3f optimistic_p95=%.3f optimistic_p99=%.3f "
                    "baseline_req_s=%.3f optimistic_req_s=%.3f "
                    "baseline_publishes=%d optimistic_publishes=%d"
                    % (
                        process_count,
                        baseline["p50_ms"], baseline["p95_ms"], baseline["p99_ms"],
                        optimized["p50_ms"], optimized["p95_ms"], optimized["p99_ms"],
                        baseline["throughput_req_s"], optimized["throughput_req_s"],
                        baseline["successful_anchor_publications"],
                        optimized["successful_anchor_publications"],
                    )
                )
                # Latency and publication coalescing are benchmark observations,
                # not correctness invariants. Process scheduling can serialize a
                # two-worker batch on a shared CI runner, making strict per-run
                # performance assertions flaky. Keep correctness fail-closed and
                # report performance for repeated, controlled benchmark analysis.
                self.assertGreater(optimized["successful_anchor_publications"], 0)
                self.assertLessEqual(
                    optimized["successful_anchor_publications"], process_count
                )
                self.assertGreater(optimized["p95_ms"], 0.0)
                self.assertGreater(optimized["throughput_req_s"], 0.0)

                # Every worker must have returned only after the independent
                # HTTPS anchor reached the exact final local ledger head.
                final_local = ReceiptStore(
                    str(Path(self.tmp.name) / ("optimistic-%d-receipts.sqlite3" % process_count)),
                    SECRET,
                ).audit_snapshot()
                final_remote = HTTPSCheckpointAnchor(
                    self.endpoint, TOKEN, timeout=5.0
                ).load(final_local["store_id"])
                self.assertIsNotNone(final_remote)
                self.assertEqual(final_remote["sequence"], final_local["sequence"])
                self.assertEqual(final_remote["head_hash"], final_local["head_hash"])
                self.assertEqual(final_local["sequence"], process_count)


if __name__ == "__main__":
    unittest.main()

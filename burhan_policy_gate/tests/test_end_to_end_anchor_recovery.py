"""End-to-end HTTPS checkpoint recovery against separate SQLite files.

The receipt ledger and anchor use distinct SQLite databases and communicate
only through the production HTTPS client and authenticated HTTP service.
"""
from __future__ import annotations

import json
import math
import multiprocessing
import os
import statistics
import time
import shutil
import sqlite3
import ssl
import subprocess
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from contextlib import closing
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from policy_gate.checkpoint import CheckpointError, publish_checkpoint, verify_checkpoint
from policy_gate.commit_protocol import ensure_external_checkpoint
from policy_gate.server import create_server
from policy_gate.checkpoint_service import CheckpointRepository, make_handler
from policy_gate.https_anchor import HTTPSCheckpointAnchor
from policy_gate.store import ReceiptStore


TOKEN = "end-to-end-anchor-token-" + "z" * 40
RECEIPT_SECRET = b"end-to-end-receipt-secret-32-bytes!"




class _AdversarialPolicyEngine:
    def decide(self, request):
        request_hash = __import__("hashlib").sha256(
            json.dumps(request, sort_keys=True).encode("utf-8")
        ).hexdigest()
        return {
            "decision": "BLOCK",
            "policy_version": "refund-policy.v1",
            "case": {"transaction_id": str(request.get("case_id", "adversarial"))},
            "request_hash": request_hash,
            "udt_trace": [],
            "replay_status": "VERIFIED",
            "attestation_valid": True,
            "reason_codes": ["adversarial_acceptance"],
            "gate_outcome": "BLOCK",
            "gate_invoked": True,
            "warrant_upstream_truth_status": "OK",
            "warrant_verdict": "SUPPORTED",
            "ebi_epistemic_state": "known_claim",
            "ebi_conflict_state": "none",
            "ebi_epistemic_verdict": "SUPPORTED",
            "ebi_decision_verdict": "ALLOW",
        }


def _run_policy_gate_process(db_path, endpoint, token, ready_queue, stop_event):
    """Start an independent HTTP process sharing only the receipt DB and anchor."""
    try:
        store = ReceiptStore(db_path, RECEIPT_SECRET)
        anchor = HTTPSCheckpointAnchor(endpoint, token, timeout=4.0)
        app = create_server(
            "127.0.0.1", 0, store=store, engine=_AdversarialPolicyEngine(),
            checkpoint_anchor=anchor, require_external_checkpoint=True,
        )
        app.timeout = 0.2
        app.daemon_threads = True
        ready_queue.put({"port": app.server_port})
        while not stop_event.is_set():
            app.handle_request()
        app.server_close()
    except BaseException as exc:
        ready_queue.put({"error": type(exc).__name__ + ": " + str(exc)})
        raise


class EndToEndAnchorRecoveryTests(unittest.TestCase):
    def setUp(self):
        openssl = shutil.which("openssl")
        if not openssl:
            self.skipTest("openssl executable is required for the local TLS integration test")

        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.receipt_db = str(root / "policy-gate" / "receipts.sqlite3")
        self.anchor_db = str(root / "independent-anchor" / "checkpoints.sqlite3")
        self.backup_db = str(root / "old-receipt-backup.sqlite3")
        self.cert = str(root / "anchor-cert.pem")
        self.key = str(root / "anchor-key.pem")

        subprocess.run(
            [
                openssl, "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                "-keyout", self.key, "-out", self.cert, "-days", "1",
                "-subj", "/CN=127.0.0.1",
                "-addext", "subjectAltName=IP:127.0.0.1",
                "-addext", "basicConstraints=critical,CA:TRUE",
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        self.trust_env = patch.dict(os.environ, {"SSL_CERT_FILE": self.cert})
        self.trust_env.start()
        self.addCleanup(self.trust_env.stop)

        self.store = ReceiptStore(self.receipt_db, RECEIPT_SECRET)
        self._start_anchor_service()

    def _start_anchor_service(self):
        repository = CheckpointRepository(self.anchor_db)
        self.server = ThreadingHTTPServer(
            ("127.0.0.1", 0),
            make_handler(repository, {"tenant-a": TOKEN}),
        )
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(self.cert, self.key)
        self.server.socket = context.wrap_socket(self.server.socket, server_side=True)
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        endpoint = "https://127.0.0.1:%d" % self.server.server_port
        self.anchor = HTTPSCheckpointAnchor(endpoint, TOKEN, timeout=3.0)

    def _stop_anchor_service(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)

    def tearDown(self):
        if hasattr(self, "server"):
            self._stop_anchor_service()
        self.temp.cleanup()

    def _add_receipt(self, receipt_id):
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

    def _backup_receipt_database(self, destination):
        with closing(sqlite3.connect(self.receipt_db)) as source:
            with closing(sqlite3.connect(destination)) as target:
                source.backup(target)

    def _restore_receipt_database(self, source_path):
        # SQLite's backup API restores a consistent database image, including
        # committed WAL content, without copying transient -wal/-shm sidecars.
        with closing(sqlite3.connect(source_path)) as source:
            with closing(sqlite3.connect(self.receipt_db)) as target:
                source.backup(target)

    def test_https_publish_restart_and_old_snapshot_restore_detection(self):
        self._add_receipt("receipt-1")
        first = publish_checkpoint(self.store, self.anchor)
        self.assertEqual(first["sequence"], 1)
        self.assertEqual(verify_checkpoint(self.store, self.anchor)["status"], "verified")

        # Preserve a consistent old backup at the last anchored sequence.
        self._backup_receipt_database(self.backup_db)

        self._add_receipt("receipt-2")
        second = publish_checkpoint(self.store, self.anchor)
        self.assertEqual(second["sequence"], 2)
        self.assertEqual(verify_checkpoint(self.store, self.anchor)["sequence"], 2)

        # Restart the anchor process against the same, separate persistent DB.
        self._stop_anchor_service()
        self._start_anchor_service()
        self.assertEqual(self.anchor.load(first["store_id"])["sequence"], 2)
        self.assertEqual(verify_checkpoint(self.store, self.anchor)["sequence"], 2)

        # Restore a valid but stale local backup. The independent anchor must
        # detect that the local receipt ledger is behind its retained head.
        self._restore_receipt_database(self.backup_db)
        with self.assertRaises(CheckpointError) as caught:
            verify_checkpoint(self.store, self.anchor)
        self.assertEqual(
            caught.exception.code,
            "tail_truncation_or_rollback_detected",
        )


    def test_anchor_ack_loss_is_recoverable_without_duplicate_receipt(self):
        self._add_receipt("receipt-ack-loss")
        original_publish = self.anchor.publish

        def publish_then_lose_ack(checkpoint, *, expected_sequence):
            original_publish(checkpoint, expected_sequence=expected_sequence)
            raise OSError("simulated process/network failure after remote commit")

        with patch.object(self.anchor, "publish", side_effect=publish_then_lose_ack):
            with self.assertRaises(CheckpointError) as caught:
                ensure_external_checkpoint(self.store, self.anchor)
        self.assertEqual(caught.exception.code, "checkpoint_anchor_unavailable")

        committed = ensure_external_checkpoint(self.store, self.anchor)
        self.assertEqual(committed["commit_status"], "externally_committed")
        self.assertEqual(committed["sequence"], 1)
        self.assertEqual(self.anchor.load(self.store.audit_snapshot()["store_id"])["sequence"], 1)
        self.assertTrue(self.store.get("receipt-ack-loss")["integrity_valid"])

    def test_anchor_outage_never_reports_external_commit(self):
        self._add_receipt("receipt-anchor-outage")
        with patch.object(self.anchor, "load", side_effect=OSError("anchor offline")):
            with self.assertRaises(CheckpointError) as caught:
                ensure_external_checkpoint(self.store, self.anchor)
        self.assertEqual(caught.exception.code, "checkpoint_anchor_unavailable")
        self.assertEqual(self.store.audit_snapshot()["sequence"], 1)

    def test_concurrent_commit_callers_confirm_one_serialized_head(self):
        for index in range(12):
            self._add_receipt("receipt-concurrent-%02d" % index)
        with ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(
                lambda _index: ensure_external_checkpoint(self.store, self.anchor),
                range(12),
            ))
        self.assertTrue(all(item["commit_status"] == "externally_committed" for item in results))
        self.assertTrue(all(item["sequence"] == 12 for item in results))
        self.assertEqual(verify_checkpoint(self.store, self.anchor)["sequence"], 12)

    def test_restored_local_backup_cannot_be_acknowledged_as_committed(self):
        self._add_receipt("receipt-before-backup")
        ensure_external_checkpoint(self.store, self.anchor)
        self._backup_receipt_database(self.backup_db)
        self._add_receipt("receipt-after-backup")
        ensure_external_checkpoint(self.store, self.anchor)
        self._restore_receipt_database(self.backup_db)
        with self.assertRaises(CheckpointError) as caught:
            ensure_external_checkpoint(self.store, self.anchor)
        self.assertEqual(caught.exception.code, "local_ledger_rollback_detected")

    def test_http_200_waits_for_anchor_and_idempotent_retry_confirms_pending_receipt(self):
        class StubEngine:
            def decide(self, _request):
                return {
                    "decision": "BLOCK",
                    "policy_version": "refund-policy.v1",
                    "case": {"transaction_id": "order-commit-test"},
                    "request_hash": "request-commit-test",
                    "udt_trace": [],
                    "replay_status": "VERIFIED",
                    "attestation_valid": True,
                    "reason_codes": ["test"],
                    "gate_outcome": "BLOCK",
                    "gate_invoked": True,
                    "warrant_upstream_truth_status": "OK",
                    "warrant_verdict": "SUPPORTED",
                    "ebi_epistemic_state": "known_claim",
                    "ebi_conflict_state": "none",
                    "ebi_epistemic_verdict": "SUPPORTED",
                    "ebi_decision_verdict": "ALLOW",
                }

        with patch.dict(os.environ, {
            "BURHAN_ATTESTATION_SECRET": "stable-test-receipt-signing-secret-0123456789"
        }):
            app = create_server(
                "127.0.0.1", 0, store=self.store, engine=StubEngine(),
                checkpoint_anchor=self.anchor, require_external_checkpoint=True,
            )
        app_thread = threading.Thread(target=app.serve_forever, daemon=True)
        app_thread.start()
        base = "http://127.0.0.1:%d/decide" % app.server_address[1]
        key = "stable-request-commit-key"

        def send():
            request = Request(
                base, data=b"{}",
                headers={"Content-Type": "application/json", "Idempotency-Key": key},
                method="POST",
            )
            try:
                with urlopen(request, timeout=5) as response:
                    return response.status, response.read(), response.headers.get("X-BURHAN-Commit-Status")
            except HTTPError as exc:
                try:
                    return exc.code, exc.read(), exc.headers.get("X-BURHAN-Commit-Status")
                finally:
                    exc.close()

        try:
            with patch.object(self.anchor, "load", side_effect=OSError("anchor unavailable")):
                status, raw, commit_header = send()
            self.assertEqual(status, 503)
            self.assertEqual(json.loads(raw)["commit_status"], "PENDING")
            self.assertEqual(self.store.audit_snapshot()["sequence"], 1)

            # CAS succeeds remotely, but its independent read-back is lost.
            # The HTTP layer must remain 503/PENDING rather than returning 200.
            original_load = self.anchor.load
            readback_calls = {"count": 0}

            def disconnect_after_publish(store_id):
                readback_calls["count"] += 1
                if readback_calls["count"] == 1:
                    return original_load(store_id)
                if readback_calls["count"] == 2:
                    raise OSError("read-back connection lost after CAS")
                return original_load(store_id)

            with patch.object(self.anchor, "load", side_effect=disconnect_after_publish):
                status, raw, commit_header = send()
            self.assertEqual(status, 503)
            self.assertEqual(json.loads(raw)["commit_status"], "PENDING")
            self.assertNotEqual(commit_header, "externally_committed")
            self.assertEqual(original_load(self.store.audit_snapshot()["store_id"])["sequence"], 1)

            status, raw, commit_header = send()
            self.assertEqual(status, 200)
            committed = json.loads(raw)
            self.assertEqual(commit_header, "externally_committed")
            self.assertEqual(self.anchor.load(self.store.audit_snapshot()["store_id"])["sequence"], 1)
            self.assertTrue(self.store.get(committed["receipt_id"])["integrity_valid"])

            status, raw, commit_header = send()
            self.assertEqual(status, 200)
            replay = json.loads(raw)
            self.assertEqual(commit_header, "externally_committed")
            self.assertEqual(replay["receipt_id"], committed["receipt_id"])
            self.assertTrue(self.store.get(replay["receipt_id"])["integrity_valid"])
            self.assertEqual(self.store.audit_snapshot()["sequence"], 1)
        finally:
            app.shutdown()
            app.server_close()
            app_thread.join(timeout=3)



    def test_restored_backup_cannot_be_reanchored_after_divergent_appends(self):
        self._add_receipt("receipt-prefix-original")
        ensure_external_checkpoint(self.store, self.anchor)
        self._backup_receipt_database(self.backup_db)
        self._add_receipt("receipt-anchored-second")
        ensure_external_checkpoint(self.store, self.anchor)
        self._restore_receipt_database(self.backup_db)

        # The restored database is behind the anchor. Appending enough new
        # rows to exceed the remote sequence must not make the fork acceptable.
        self._add_receipt("receipt-fork-a")
        self._add_receipt("receipt-fork-b")
        with self.assertRaises(CheckpointError) as caught:
            ensure_external_checkpoint(self.store, self.anchor)
        self.assertEqual(caught.exception.code, "ledger_prefix_mismatch")



    def test_pending_receipt_survives_policy_process_restart(self):
        self._add_receipt("receipt-process-restart")
        with patch.object(self.anchor, "load", side_effect=OSError("anchor unavailable")):
            with self.assertRaises(CheckpointError):
                ensure_external_checkpoint(self.store, self.anchor)

        # Reconstruct the store as a fresh process would after a crash. The
        # committed local receipt remains pending until the independent anchor
        # acknowledges it.
        restarted_store = ReceiptStore(self.receipt_db, RECEIPT_SECRET)
        committed = ensure_external_checkpoint(restarted_store, self.anchor)
        self.assertEqual(committed["commit_status"], "externally_committed")
        self.assertEqual(committed["sequence"], 1)





    def test_publish_failure_before_remote_write_is_recoverable_and_signed(self):
        self._add_receipt("receipt-publish-before-write")
        with patch.object(self.anchor, "publish", side_effect=OSError("connection dropped before publish")):
            with self.assertRaises(CheckpointError) as caught:
                ensure_external_checkpoint(self.store, self.anchor)
        self.assertEqual(caught.exception.code, "checkpoint_anchor_unavailable")
        self.assertIsNone(self.anchor.load(self.store.audit_snapshot()["store_id"]))

        result = ensure_external_checkpoint(self.store, self.anchor)
        stored = self.store.get("receipt-publish-before-write")
        self.assertEqual(result["commit_status"], "externally_committed")
        self.assertTrue(stored["integrity_valid"])
        self.assertEqual(result["sequence"], 1)

    def test_readback_disconnect_after_remote_publish_is_recoverable_and_signed(self):
        self._add_receipt("receipt-readback-disconnect")
        original_load = self.anchor.load
        calls = {"count": 0}

        def disconnect_only_during_readback(store_id):
            calls["count"] += 1
            if calls["count"] == 1:
                return original_load(store_id)
            # The optimistic protocol performs an initial anchor read and
            # then an independent read-back after CAS publication.
            # Fail only at that final confirmation read.
            if calls["count"] == 2:
                raise OSError("connection dropped after publish, before read-back")
            return original_load(store_id)

        with patch.object(self.anchor, "load", side_effect=disconnect_only_during_readback):
            with self.assertRaises(CheckpointError) as caught:
                ensure_external_checkpoint(self.store, self.anchor)
        self.assertEqual(caught.exception.code, "checkpoint_anchor_unavailable")
        self.assertEqual(original_load(self.store.audit_snapshot()["store_id"])["sequence"], 1)

        result = ensure_external_checkpoint(self.store, self.anchor)
        stored = self.store.get("receipt-readback-disconnect")
        self.assertEqual(result["commit_status"], "externally_committed")
        self.assertTrue(stored["integrity_valid"])
        self.assertEqual(result["sequence"], 1)

    def test_two_independent_policy_gate_processes_share_ledger_and_anchor_under_load(self):
        ctx = multiprocessing.get_context("spawn")
        ready = ctx.Queue()
        stop = ctx.Event()
        processes = []
        ports = []
        secret = "stable-adversarial-receipt-signing-secret-0123456789"
        with patch.dict(os.environ, {"BURHAN_ATTESTATION_SECRET": secret}):
            try:
                # Start each process to readiness in sequence to avoid racing
                # their one-time SQLite schema/trigger initialization.
                for _ in range(2):
                    process = ctx.Process(
                        target=_run_policy_gate_process,
                        args=(self.receipt_db, self.anchor._base_url, TOKEN, ready, stop),
                    )
                    process.start()
                    processes.append(process)
                    message = ready.get(timeout=20)
                    if "error" in message:
                        self.fail("Policy Gate child failed to start: " + message["error"])
                    ports.append(message["port"])

                def request_one(index, *, measure=True):
                    endpoint = "http://127.0.0.1:%d/decide" % ports[index % len(ports)]
                    payload = json.dumps({"case_id": "load-%03d" % index}).encode("utf-8")
                    req = Request(
                        endpoint, data=payload,
                        headers={
                            "Content-Type": "application/json",
                            "Idempotency-Key": "adversarial-load-%03d" % index,
                        },
                        method="POST",
                    )
                    started = time.perf_counter()
                    with urlopen(req, timeout=15) as response:
                        body = json.loads(response.read().decode("utf-8"))
                        elapsed = time.perf_counter() - started
                        return {
                            "status": response.status,
                            "commit": response.headers.get("X-BURHAN-Commit-Status"),
                            "receipt": body,
                            "elapsed": elapsed if measure else 0.0,
                        }

                baseline = [request_one(i) for i in range(4)]
                self.assertTrue(all(item["status"] == 200 for item in baseline))
                self.assertTrue(all(item["commit"] == "externally_committed" for item in baseline))

                load_count = 32
                wall_started = time.perf_counter()
                with ThreadPoolExecutor(max_workers=16) as pool:
                    loaded = list(pool.map(request_one, range(4, 4 + load_count)))
                wall_elapsed = time.perf_counter() - wall_started

                self.assertEqual(len(loaded), load_count)
                self.assertTrue(all(item["status"] == 200 for item in loaded))
                self.assertTrue(all(item["commit"] == "externally_committed" for item in loaded))
                all_results = baseline + loaded
                receipt_ids = [item["receipt"]["receipt_id"] for item in all_results]
                self.assertEqual(len(set(receipt_ids)), len(receipt_ids))

                for receipt_id in receipt_ids:
                    receipt = self.store.get(receipt_id)
                    self.assertIsNotNone(receipt)
                    self.assertTrue(receipt["integrity_valid"], receipt_id)

                local = self.store.audit_snapshot()
                remote = self.anchor.load(local["store_id"])
                self.assertEqual(local["sequence"], 4 + load_count)
                self.assertEqual(remote["sequence"], local["sequence"])
                self.assertEqual(remote["head_hash"], local["head_hash"])

                baseline_latencies = sorted(item["elapsed"] for item in baseline)
                loaded_latencies = sorted(item["elapsed"] for item in loaded)
                p95_index = max(0, math.ceil(0.95 * len(loaded_latencies)) - 1)
                report = {
                    "policy_gate_processes": 2,
                    "receipt_database_count": 1,
                    "independent_anchor_database_count": 1,
                    "baseline_requests": len(baseline),
                    "concurrent_requests": load_count,
                    "concurrent_workers": 16,
                    "baseline_median_ms": round(statistics.median(baseline_latencies) * 1000, 3),
                    "loaded_median_ms": round(statistics.median(loaded_latencies) * 1000, 3),
                    "median_latency_degradation_ratio": round(
                        statistics.median(loaded_latencies) / max(statistics.median(baseline_latencies), 1e-9), 3
                    ),
                    "loaded_p95_ms": round(loaded_latencies[p95_index] * 1000, 3),
                    "loaded_max_ms": round(max(loaded_latencies) * 1000, 3),
                    "loaded_throughput_requests_per_second": round(load_count / wall_elapsed, 3),
                    "all_receipts_signature_valid": True,
                    "all_responses_externally_committed": True,
                }
                print("BURHAN_ADVERSARIAL_LATENCY_REPORT=" + json.dumps(report, sort_keys=True))
            finally:
                stop.set()
                for process in processes:
                    process.join(timeout=10)
                    if process.is_alive():
                        process.terminate()
                        process.join(timeout=3)
                self.assertTrue(all(process.exitcode == 0 for process in processes))


if __name__ == "__main__":
    unittest.main()

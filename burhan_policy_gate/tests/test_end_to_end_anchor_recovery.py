"""End-to-end HTTPS checkpoint recovery against separate SQLite files.

The receipt ledger and anchor use distinct SQLite databases and communicate
only through the production HTTPS client and authenticated HTTP service.
"""
from __future__ import annotations

import os
import shutil
import sqlite3
import ssl
import subprocess
import tempfile
import threading
import unittest
from contextlib import closing
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from policy_gate.checkpoint import CheckpointError, publish_checkpoint, verify_checkpoint
from policy_gate.checkpoint_service import CheckpointRepository, make_handler
from policy_gate.https_anchor import HTTPSCheckpointAnchor
from policy_gate.store import ReceiptStore


TOKEN = "end-to-end-anchor-token-" + "z" * 40
RECEIPT_SECRET = b"end-to-end-receipt-secret-32-bytes!"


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


if __name__ == "__main__":
    unittest.main()

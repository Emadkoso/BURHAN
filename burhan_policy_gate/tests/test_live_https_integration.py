"""Live TLS integration between HTTPSCheckpointAnchor and the SQLite service."""
from __future__ import annotations

import os
import shutil
import socket
import ssl
import subprocess
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from policy_gate.checkpoint import CheckpointAnchorConflict, CheckpointError
from policy_gate.checkpoint_service import CheckpointRepository, make_handler
from policy_gate.https_anchor import HTTPSCheckpointAnchor


TOKEN = "live-integration-token-" + "x" * 40
STORE = "live-ledger"


class LiveHTTPSIntegrationTests(unittest.TestCase):
    def setUp(self):
        openssl = shutil.which("openssl")
        if not openssl:
            self.skipTest("openssl executable is required to generate an ephemeral test certificate")

        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.cert = root / "server-cert.pem"
        self.key = root / "server-key.pem"
        subprocess.run(
            [
                openssl, "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                "-keyout", str(self.key), "-out", str(self.cert), "-days", "1",
                "-subj", "/CN=127.0.0.1",
                "-addext", "subjectAltName=IP:127.0.0.1",
                "-addext", "basicConstraints=critical,CA:TRUE",
            ],
            check=True,
            capture_output=True,
            text=True,
        )

        repository = CheckpointRepository(str(root / "anchor.sqlite3"))
        self.server = ThreadingHTTPServer(
            ("127.0.0.1", 0),
            make_handler(repository, {"tenant-a": TOKEN}),
        )
        server_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        server_context.load_cert_chain(str(self.cert), str(self.key))
        self.server.socket = server_context.wrap_socket(self.server.socket, server_side=True)
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.endpoint = "https://127.0.0.1:%d" % self.server.server_port

        # Trust only this ephemeral test CA; the client still performs normal
        # certificate-chain and hostname verification.
        self.env = patch.dict(os.environ, {"SSL_CERT_FILE": str(self.cert)})
        self.env.start()
        self.addCleanup(self.env.stop)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)
        self.tmp.cleanup()

    def test_real_tls_publish_load_idempotency_and_conflict(self):
        anchor = HTTPSCheckpointAnchor(self.endpoint, TOKEN, timeout=3.0)
        checkpoint = {
            "schema_version": "burhan.receipt-checkpoint.v1",
            "store_id": STORE,
            "sequence": 0,
            "receipt_count": 0,
            "head_hash": "a" * 64,
            "anchored_at": "2026-12-29T00:00:00Z",
        }

        anchor.publish(checkpoint, expected_sequence=None)
        self.assertEqual(anchor.load(STORE), checkpoint)

        # Same sequence and same head are an idempotent retry.
        anchor.publish(checkpoint, expected_sequence=0)
        self.assertEqual(anchor.load(STORE), checkpoint)

        # Same sequence with a different head must remain a distinct CAS conflict.
        conflicting = dict(checkpoint, head_hash="b" * 64)
        with self.assertRaises(CheckpointAnchorConflict) as caught:
            anchor.publish(conflicting, expected_sequence=0)
        self.assertEqual(caught.exception.code, "checkpoint_anchor_conflict")

    def test_tls_hostname_verification_is_not_disabled(self):
        anchor = HTTPSCheckpointAnchor(
            self.endpoint.replace("127.0.0.1", "localhost"), TOKEN, timeout=3.0
        )
        original_getaddrinfo = socket.getaddrinfo

        def resolve_localhost_to_same_listener(host, port, *args, **kwargs):
            if host == "localhost":
                return original_getaddrinfo("127.0.0.1", port, *args, **kwargs)
            return original_getaddrinfo(host, port, *args, **kwargs)

        # Force the same TCP listener so this assertion tests hostname
        # verification rather than an IPv4/IPv6 connection-refused path.
        with patch("socket.getaddrinfo", side_effect=resolve_localhost_to_same_listener):
            with self.assertRaises(CheckpointError) as caught:
                anchor.load(STORE)
        self.assertEqual(caught.exception.code, "checkpoint_anchor_unavailable")


if __name__ == "__main__":
    unittest.main()

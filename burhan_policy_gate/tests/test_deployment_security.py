"""Deployment-boundary regression tests for the Policy Gate HTTP server."""
from __future__ import annotations

import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from policy_gate.server import create_server


class DeploymentSecurityTests(unittest.TestCase):
    def setUp(self):
        self.old_token = os.environ.get("BURHAN_POLICY_GATE_API_TOKEN")
        self.old_receipt_secret = os.environ.get("BURHAN_ATTESTATION_SECRET")
        os.environ.pop("BURHAN_POLICY_GATE_API_TOKEN", None)
        # Tests use a deterministic local-only secret; production still requires
        # the operator to provision BURHAN_ATTESTATION_SECRET explicitly.
        os.environ["BURHAN_ATTESTATION_SECRET"] = "deployment-security-test-secret-32-bytes-min"
        self.temp = tempfile.TemporaryDirectory()
        self.server = create_server(
            "127.0.0.1", 0,
            db_path=str(Path(self.temp.name) / "receipts.sqlite3"),
        )
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = "http://127.0.0.1:%s" % self.server.server_address[1]

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.temp.cleanup()
        if self.old_token is None:
            os.environ.pop("BURHAN_POLICY_GATE_API_TOKEN", None)
        else:
            os.environ["BURHAN_POLICY_GATE_API_TOKEN"] = self.old_token
        if self.old_receipt_secret is None:
            os.environ.pop("BURHAN_ATTESTATION_SECRET", None)
        else:
            os.environ["BURHAN_ATTESTATION_SECRET"] = self.old_receipt_secret

    def test_non_loopback_binding_requires_long_api_token(self):
        old = os.environ.get("BURHAN_POLICY_GATE_API_TOKEN")
        try:
            os.environ.pop("BURHAN_POLICY_GATE_API_TOKEN", None)
            with self.assertRaisesRegex(RuntimeError, "Non-loopback binding requires"):
                create_server(
                    "0.0.0.0", 0,
                    db_path=str(Path(self.temp.name) / "unsafe.sqlite3"),
                )
            os.environ["BURHAN_POLICY_GATE_API_TOKEN"] = "short"
            with self.assertRaisesRegex(RuntimeError, "at least 32 bytes"):
                create_server(
                    "0.0.0.0", 0,
                    db_path=str(Path(self.temp.name) / "short.sqlite3"),
                )
        finally:
            if old is None:
                os.environ.pop("BURHAN_POLICY_GATE_API_TOKEN", None)
            else:
                os.environ["BURHAN_POLICY_GATE_API_TOKEN"] = old

    def test_authentication_required_for_receipts_and_decisions(self):
        token = "T" * 40
        os.environ["BURHAN_POLICY_GATE_API_TOKEN"] = token
        server = create_server(
            "127.0.0.1", 0,
            db_path=str(Path(self.temp.name) / "authenticated.sqlite3"),
        )
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = "http://127.0.0.1:%s" % server.server_address[1]
        try:
            for url in (base + "/receipt/not-found", base + "/decide"):
                request = Request(url, data=b"{}", method="POST" if url.endswith("/decide") else "GET")
                with self.assertRaises(HTTPError) as caught:
                    urlopen(request, timeout=5)
                self.assertEqual(caught.exception.code, 401)
                caught.exception.close()

            req = Request(
                base + "/receipt/not-found",
                headers={"Authorization": "Bearer " + token},
            )
            with self.assertRaises(HTTPError) as caught:
                urlopen(req, timeout=5)
            self.assertEqual(caught.exception.code, 404)
            caught.exception.close()
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    def test_json_content_type_is_required(self):
        req = Request(
            self.base + "/decide",
            data=b"{}",
            headers={"Content-Type": "text/plain"},
            method="POST",
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(req, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 415)
            self.assertEqual(
                json.loads(caught.exception.read())["error"],
                "content_type_must_be_application_json",
            )
        finally:
            caught.exception.close()

    def test_health_discloses_security_posture_without_secrets(self):
        with urlopen(self.base + "/health", timeout=5) as response:
            body = json.loads(response.read().decode("utf-8"))
            self.assertEqual(body["version"], "0.1.0")
            self.assertFalse(body["api_auth_required"])
            self.assertTrue(body["demo_enabled"])
            self.assertEqual(response.headers.get("Cache-Control"), "no-store")
            self.assertEqual(response.headers.get("X-Content-Type-Options"), "nosniff")


if __name__ == "__main__":
    unittest.main()

"""Integration tests for the independent checkpoint HTTP service."""
from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from policy_gate.checkpoint_service import CheckpointRepository, make_handler


TOKEN_A = "tenant-a-secret-" + "a" * 40
TOKEN_B = "tenant-b-secret-" + "b" * 40


class CheckpointServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.tmp.name) / "anchor.sqlite3")
        self.repo = CheckpointRepository(self.db_path)
        self.server = ThreadingHTTPServer(
            ("127.0.0.1", 0),
            make_handler(self.repo, {"tenant-a": TOKEN_A, "tenant-b": TOKEN_B}),
        )
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = "http://127.0.0.1:%d" % self.server.server_port

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.tmp.cleanup()

    def checkpoint(self, store="ledger", sequence=0, char="a"):
        return {
            "schema_version": "burhan.receipt-checkpoint.v1",
            "store_id": store,
            "sequence": sequence,
            "receipt_count": sequence,
            "head_hash": char * 64,
            "anchored_at": "2026-12-29T00:00:00Z",
        }

    def request(self, method, store="ledger", token=TOKEN_A, payload=None, headers=None):
        url = self.base + "/v1/checkpoints/" + store
        data = None if payload is None else json.dumps(payload).encode()
        request_headers = {"Authorization": "Bearer " + token}
        if data is not None:
            request_headers["Content-Type"] = "application/json"
        request_headers.update(headers or {})
        req = urllib.request.Request(url, data=data, headers=request_headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=3) as response:
                raw = response.read()
                return response.status, json.loads(raw) if raw else None
        except urllib.error.HTTPError as exc:
            raw = exc.read()
            return exc.code, json.loads(raw) if raw else None

    def publish_payload(self, checkpoint, expected=None):
        return {"expected_sequence": expected, "checkpoint": checkpoint}

    def test_authenticated_publish_load_and_restart_durability(self):
        cp = self.checkpoint()
        status, result = self.request("POST", payload=self.publish_payload(cp))
        self.assertEqual(status, 200)
        self.assertEqual(result["checkpoint"], cp)
        self.assertEqual(self.request("GET")[1], cp)
        restarted = CheckpointRepository(self.db_path)
        self.assertEqual(restarted.load("tenant-a", "ledger"), cp)

    def test_tenant_isolation_and_authentication_on_reads(self):
        cp = self.checkpoint()
        self.assertEqual(self.request("POST", payload=self.publish_payload(cp))[0], 200)
        self.assertEqual(self.request("GET", token=TOKEN_B)[0], 404)
        self.assertEqual(self.request("GET", token="wrong")[0], 401)
        self.assertEqual(self.request("GET", token="")[0], 401)

    def test_compare_and_set_allows_only_one_concurrent_writer(self):
        self.assertEqual(self.request("POST", payload=self.publish_payload(self.checkpoint()))[0], 200)
        barrier = threading.Barrier(3)
        results = []

        def writer(ch):
            barrier.wait()
            cp = self.checkpoint(sequence=1, char=ch)
            results.append(self.request("POST", payload=self.publish_payload(cp, expected=0))[0])

        threads = [threading.Thread(target=writer, args=(ch,)) for ch in ("b", "c")]
        for thread in threads:
            thread.start()
        barrier.wait()
        for thread in threads:
            thread.join(timeout=4)
        self.assertCountEqual(results, [200, 409])

    def test_stale_expected_sequence_and_rollback_are_rejected(self):
        self.assertEqual(self.request("POST", payload=self.publish_payload(
            self.checkpoint(sequence=1, char="a")
        ))[0], 200)
        self.assertEqual(self.request("POST", payload=self.publish_payload(
            self.checkpoint(sequence=2, char="b"), expected=0
        ))[0], 409)
        self.assertEqual(self.request("POST", payload=self.publish_payload(
            self.checkpoint(sequence=0, char="c"), expected=1
        ))[0], 409)

    def test_same_sequence_same_head_is_idempotent_but_different_head_conflicts(self):
        cp = self.checkpoint()
        self.assertEqual(self.request("POST", payload=self.publish_payload(cp))[0], 200)
        self.assertEqual(self.request("POST", payload=self.publish_payload(cp, expected=0))[0], 200)
        changed = self.checkpoint(char="d")
        self.assertEqual(self.request("POST", payload=self.publish_payload(changed, expected=0))[0], 409)

    def test_invalid_content_type_and_payload_fail_closed(self):
        self.assertEqual(self.request("POST", payload=self.publish_payload(self.checkpoint()),
                                      headers={"Content-Type": "text/plain"})[0], 415)
        self.assertEqual(self.request("POST", payload={"expected_sequence": False,
                                                       "checkpoint": self.checkpoint()})[0], 400)
        bad = self.checkpoint()
        bad["head_hash"] = "not-a-hash"
        self.assertEqual(self.request("POST", payload=self.publish_payload(bad))[0], 400)

    def test_oversized_body_rejected_before_json_parsing(self):
        req = urllib.request.Request(
            self.base + "/v1/checkpoints/ledger",
            data=b" " * 65537,
            headers={"Authorization": "Bearer " + TOKEN_A, "Content-Type": "application/json"},
            method="POST",
        )
        try:
            urllib.request.urlopen(req, timeout=3)
            self.fail("expected HTTP 413")
        except urllib.error.HTTPError as exc:
            self.assertEqual(exc.code, 413)


if __name__ == "__main__":
    unittest.main()

"""HTTPS checkpoint adapter contract tests; transport is isolated from the network."""
from __future__ import annotations

import io
import json
import os
import unittest
import urllib.error
from unittest.mock import patch

from policy_gate.checkpoint import CheckpointAnchorConflict, CheckpointError
from policy_gate.https_anchor import HTTPSCheckpointAnchor


TOKEN = "test-token-that-is-long-enough-for-auth"
STORE = "store/alpha"
CHECKPOINT = {
    "schema_version": "burhan.receipt-checkpoint.v1",
    "store_id": STORE,
    "sequence": 2,
    "receipt_count": 2,
    "head_hash": "a" * 64,
    "anchored_at": "2026-12-29T10:00:00Z",
}


class FakeResponse:
    def __init__(self, body, status=200):
        self._body = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.status = status

    def read(self, size=-1):
        return self._body[:size]

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


class FakeOpener:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.request = None
        self.timeout = None

    def open(self, request, timeout):
        self.request = request
        self.timeout = timeout
        if self.error:
            raise self.error
        return self.response


class HTTPSAnchorTests(unittest.TestCase):
    def anchor(self, response=None, error=None):
        anchor = HTTPSCheckpointAnchor("https://audit.example/api", TOKEN, timeout=1.25)
        fake = FakeOpener(response, error)
        anchor._opener = fake
        return anchor, fake

    def test_requires_https_and_strong_token_and_finite_timeout(self):
        with self.assertRaises(ValueError):
            HTTPSCheckpointAnchor("http://audit.example", TOKEN)
        with self.assertRaises(ValueError):
            HTTPSCheckpointAnchor("https://user:pass@audit.example", TOKEN)
        with self.assertRaises(ValueError):
            HTTPSCheckpointAnchor("https://audit.example", "short")
        with self.assertRaises(ValueError):
            HTTPSCheckpointAnchor("https://audit.example", TOKEN, timeout=float("inf"))

    def test_load_sends_bearer_and_encodes_store_id(self):
        anchor, fake = self.anchor(FakeResponse(CHECKPOINT))
        self.assertEqual(anchor.load(STORE), CHECKPOINT)
        self.assertEqual(fake.request.full_url, "https://audit.example/api/v1/checkpoints/store%2Falpha")
        self.assertEqual(fake.request.get_method(), "GET")
        self.assertEqual(fake.request.get_header("Authorization"), "Bearer " + TOKEN)
        self.assertEqual(fake.timeout, 1.25)

    def test_load_404_means_no_checkpoint(self):
        anchor, _ = self.anchor(error=urllib.error.HTTPError("u", 404, "missing", {}, io.BytesIO()))
        self.assertIsNone(anchor.load(STORE))

    def test_load_rejects_malformed_checkpoint(self):
        anchor, _ = self.anchor(FakeResponse({"store_id": STORE, "sequence": 2}))
        with self.assertRaises(CheckpointError) as caught:
            anchor.load(STORE)
        self.assertEqual(caught.exception.code, "invalid_external_checkpoint")

    def test_load_fails_closed_on_service_outage(self):
        anchor, _ = self.anchor(error=OSError("network down"))
        with self.assertRaises(CheckpointError) as caught:
            anchor.load(STORE)
        self.assertEqual(caught.exception.code, "checkpoint_anchor_unavailable")

    def test_publish_sends_atomic_cas_contract_and_validates_echo(self):
        anchor, fake = self.anchor(FakeResponse({"checkpoint": CHECKPOINT}))
        anchor.publish(CHECKPOINT, expected_sequence=1)
        self.assertEqual(fake.request.get_method(), "POST")
        payload = json.loads(fake.request.data.decode())
        self.assertEqual(payload, {"expected_sequence": 1, "checkpoint": CHECKPOINT})
        self.assertEqual(fake.request.get_header("Content-type"), "application/json")

    def test_publish_conflict_is_distinct_from_outage(self):
        error = urllib.error.HTTPError("u", 409, "conflict", {}, io.BytesIO())
        anchor, _ = self.anchor(error=error)
        with self.assertRaises(CheckpointAnchorConflict) as caught:
            anchor.publish(CHECKPOINT, expected_sequence=1)
        self.assertEqual(caught.exception.code, "checkpoint_anchor_conflict")

    def test_publish_rejects_mismatched_server_echo(self):
        changed = dict(CHECKPOINT, head_hash="b" * 64)
        anchor, _ = self.anchor(FakeResponse({"checkpoint": changed}))
        with self.assertRaises(CheckpointError) as caught:
            anchor.publish(CHECKPOINT, expected_sequence=1)
        self.assertEqual(caught.exception.code, "invalid_external_checkpoint")

    def test_redirect_is_not_followed_and_credentials_are_not_in_errors(self):
        error = urllib.error.HTTPError("u", 302, "redirect", {}, io.BytesIO())
        anchor, _ = self.anchor(error=error)
        with self.assertRaises(CheckpointError) as caught:
            anchor.load(STORE)
        self.assertEqual(caught.exception.code, "checkpoint_anchor_unavailable")
        self.assertNotIn(TOKEN, str(caught.exception))

    def test_from_env_requires_both_values(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ValueError):
                HTTPSCheckpointAnchor.from_env()


if __name__ == "__main__":
    unittest.main()

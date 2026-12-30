import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from burhan_epli import EPLIEngine, SourceDescriptor
from burhan_epli.stores import atomic_write as real_atomic_write


class EPLIRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.engine = EPLIEngine(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_manifest_write_interruption_leaves_raw_object_reusable(self):
        raw = b"interruption fixture"
        digest = hashlib.sha256(raw).hexdigest()
        original = self.engine._raw_path(digest)
        calls = {"count": 0}

        def fail_manifest_once(path, data, **kwargs):
            calls["count"] += 1
            if calls["count"] == 2:
                raise OSError("simulated interruption before manifest commit")
            return real_atomic_write(path, data, **kwargs)

        with patch("burhan_epli.engine.atomic_write", side_effect=fail_manifest_once):
            with self.assertRaises(OSError):
                self.engine.seal_envelope(raw, source=SourceDescriptor("interrupted-source"))
        self.assertEqual(original.read_bytes(), raw)

        receipt = self.engine.seal_envelope(raw, source=SourceDescriptor("retry-source"))
        self.assertEqual(receipt.content_sha256, digest)
        self.assertEqual(self.engine.verify_envelope(receipt.envelope_id).status, "INTEGRITY_VALID")
        self.assertEqual(original.read_bytes(), raw)

    def test_expired_retention_metadata_never_deletes_raw_automatically(self):
        raw = b"retention must not trigger implicit deletion"
        receipt = self.engine.seal_envelope(
            raw,
            source=SourceDescriptor("retention-source"),
            retention_policy={"policy_id": "expired-fixture", "retain_until": "2000-01-01T00:00:00Z"},
        )
        manifest = self.engine._load_manifest(receipt.envelope_id)[0]
        object_path = self.root / manifest["storage"]["object_key"]
        self.assertTrue(object_path.exists())
        self.assertEqual(object_path.read_bytes(), raw)


if __name__ == "__main__":
    unittest.main()

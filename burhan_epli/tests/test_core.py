import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from burhan_epli import EPLIEngine, SourceDescriptor
from burhan_epli.engine import EPLIError


class EPLICoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.engine = EPLIEngine(self.root)
        self.source = SourceDescriptor("issuer-A", source_event_id="event-1", authentication_state="UNKNOWN")

    def tearDown(self):
        self.tmp.cleanup()

    def test_seal_verify_and_restore_byte_identical(self):
        raw = "evidence: café; envelope".encode()
        receipt = self.engine.seal_envelope(raw, source=self.source, media_type="text/plain")
        verified = self.engine.verify_envelope(receipt.envelope_id)
        self.assertEqual(verified.status, "INTEGRITY_VALID")
        target = self.root / "restored.bin"
        restored = self.engine.restore_envelope(receipt.envelope_id, destination=target)
        self.assertTrue(restored.restored)
        self.assertEqual(target.read_bytes(), raw)

    def test_duplicate_bytes_keep_distinct_provenance(self):
        a = self.engine.seal_envelope(b"same", source=SourceDescriptor("source-A"))
        b = self.engine.seal_envelope(b"same", source=SourceDescriptor("source-B"))
        self.assertNotEqual(a.envelope_id, b.envelope_id)
        ma = json.loads((self.engine.manifests_dir / (a.envelope_id + ".json")).read_text())
        mb = json.loads((self.engine.manifests_dir / (b.envelope_id + ".json")).read_text())
        self.assertNotEqual(ma["source"]["source_id"], mb["source"]["source_id"])
        self.assertEqual(a.content_sha256, b.content_sha256)

    def test_lazy_extract_uses_utf8_byte_offsets(self):
        raw = "A café marker Z".encode("utf-8")
        receipt = self.engine.seal_envelope(raw, source=self.source, media_type="text/plain")
        result = self.engine.lazy_extract(receipt.envelope_id, "café")
        span = result.spans[0]
        self.assertEqual(raw[span["byte_start"]:span["byte_end"]].decode(), "café")
        self.assertEqual(span["byte_start"], len("A ".encode()))

    def test_multiple_lazy_queries_preserve_prior_spans_and_rebuild_them(self):
        receipt = self.engine.seal_envelope(b"alpha beta gamma", source=self.source)
        self.engine.lazy_extract(receipt.envelope_id, "alpha")
        self.engine.lazy_extract(receipt.envelope_id, "gamma")
        self.assertEqual(len(self.engine.search("alpha")), 1)
        self.assertEqual(len(self.engine.search("gamma")), 1)
        self.engine.metadata.database.unlink()
        self.engine.metadata = type(self.engine.metadata)(self.engine.index_dir / "epli.sqlite3")
        self.assertEqual(self.engine.rebuild_index(), 1)
        self.assertEqual(len(self.engine.search("alpha")), 1)
        self.assertEqual(len(self.engine.search("gamma")), 1)

    def test_not_found_is_scoped_to_extracted_view(self):
        receipt = self.engine.seal_envelope(b"only source", source=self.source)
        result = self.engine.lazy_extract(receipt.envelope_id, "missing")
        self.assertEqual(result.status, "NOT_FOUND_IN_EXTRACTED_VIEW")

    def test_archive_and_restore_from_archive(self):
        receipt = self.engine.seal_envelope(b"archive me", source=self.source)
        archived = self.engine.archive_envelope(receipt.envelope_id)
        self.assertTrue(archived.verified)
        manifest = json.loads((self.engine.manifests_dir / (receipt.envelope_id + ".json")).read_text())
        raw_path = self.root / manifest["storage"]["object_key"]
        raw_path.unlink()
        restored = self.engine.restore_envelope(receipt.envelope_id, destination=self.root / "from-archive.bin")
        self.assertTrue(restored.restored)
        self.assertEqual((self.root / "from-archive.bin").read_bytes(), b"archive me")

    def test_restore_falls_back_to_valid_archive_when_raw_is_corrupt(self):
        raw = b"recover from archive despite corrupt primary"
        receipt = self.engine.seal_envelope(raw, source=self.source)
        self.engine.archive_envelope(receipt.envelope_id)
        manifest = json.loads((self.engine.manifests_dir / (receipt.envelope_id + ".json")).read_text())
        (self.root / manifest["storage"]["object_key"]).write_bytes(b"corrupt primary")
        target = self.root / "archive-fallback.bin"
        restored = self.engine.restore_envelope(receipt.envelope_id, destination=target)
        self.assertTrue(restored.restored)
        self.assertEqual(target.read_bytes(), raw)

    def test_default_restore_repairs_corrupt_primary_from_archive(self):
        raw = b"default restore repairs damaged raw"
        receipt = self.engine.seal_envelope(raw, source=self.source)
        self.engine.archive_envelope(receipt.envelope_id)
        manifest = json.loads((self.engine.manifests_dir / (receipt.envelope_id + ".json")).read_text())
        primary = self.root / manifest["storage"]["object_key"]
        primary.write_bytes(b"corrupt")
        restored = self.engine.restore_envelope(receipt.envelope_id)
        self.assertTrue(restored.restored)
        self.assertEqual(primary.read_bytes(), raw)

    def test_rebuild_index_from_manifests(self):
        receipt = self.engine.seal_envelope(b"index rebuild marker", source=self.source)
        self.engine.metadata.database.unlink()
        self.engine.metadata = type(self.engine.metadata)(self.engine.index_dir / "epli.sqlite3")
        self.assertEqual(self.engine.rebuild_index(), 1)
        self.assertIsNotNone(self.engine.metadata.envelope_row(receipt.envelope_id))

    def test_oversize_rejected_before_write(self):
        engine = EPLIEngine(self.root / "small", max_object_bytes=3)
        with self.assertRaises(ValueError):
            engine.seal_envelope(b"four", source=self.source)


if __name__ == "__main__":
    unittest.main()

import json
import tempfile
import unittest
from pathlib import Path

from burhan_epli import EPLIEngine, SourceDescriptor
from burhan_epli.engine import EPLIError
from burhan_epli.manifest import canonical_json, seal_manifest


class EPLIAdversarialTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.engine = EPLIEngine(self.root)
        self.receipt = self.engine.seal_envelope(b"trusted bytes? no, merely supplied bytes", source=SourceDescriptor("unverified-source"))

    def tearDown(self):
        self.tmp.cleanup()

    def manifest_path(self):
        return self.engine.manifests_dir / (self.receipt.envelope_id + ".json")

    def load_manifest(self):
        return json.loads(self.manifest_path().read_text())

    def save_manifest(self, manifest, reseal=False):
        if reseal:
            seal_manifest(manifest)
        self.manifest_path().write_bytes(canonical_json(manifest))

    def test_raw_byte_corruption_detected(self):
        manifest = self.load_manifest()
        raw_path = self.root / manifest["storage"]["object_key"]
        raw_path.write_bytes(b"altered")
        self.assertEqual(self.engine.verify_envelope(self.receipt.envelope_id).status, "RAW_MISSING_OR_CORRUPT")

    def test_missing_raw_detected(self):
        manifest = self.load_manifest()
        (self.root / manifest["storage"]["object_key"]).unlink()
        self.assertEqual(self.engine.verify_envelope(self.receipt.envelope_id).raw_hash_valid, False)

    def test_manifest_mutation_detected(self):
        manifest = self.load_manifest()
        manifest["source"]["source_id"] = "forged"
        self.save_manifest(manifest)
        self.assertEqual(self.engine.verify_envelope(self.receipt.envelope_id).status, "MANIFEST_CHECKSUM_MISMATCH")

    def test_path_traversal_rejected(self):
        manifest = self.load_manifest()
        manifest["storage"]["object_key"] = "../../outside"
        self.save_manifest(manifest, reseal=True)
        self.assertEqual(self.engine.verify_envelope(self.receipt.envelope_id).status, "MANIFEST_INVALID")

    def test_invalid_manifest_schema_rejected(self):
        manifest = self.load_manifest()
        manifest["schema"] = "burhan.epli.envelope.v99"
        self.save_manifest(manifest, reseal=True)
        self.assertEqual(self.engine.verify_envelope(self.receipt.envelope_id).status, "MANIFEST_INVALID")

    def test_archive_corruption_blocks_restore(self):
        self.engine.archive_envelope(self.receipt.envelope_id)
        manifest = self.load_manifest()
        archive = self.root / manifest["storage"]["archive_ref"]
        archive.write_bytes(b"broken")
        (self.root / manifest["storage"]["object_key"]).unlink()
        with self.assertRaises(EPLIError):
            self.engine.restore_envelope(self.receipt.envelope_id, destination=self.root / "restore.bin")

    def test_unsupported_extractor_and_span_mismatch_rejected(self):
        class BadExtractor:
            extractor_id = "bad"
            version = "99"
            def extract(self, raw, query):
                return [{"span_id":"x", "source_sha256":"0"*64, "byte_start":0, "byte_end":2,
                         "text":"no", "span_sha256":"0"*64, "extractor_id":"bad", "extractor_version":"98"}]
        with self.assertRaises(EPLIError):
            self.engine.lazy_extract(self.receipt.envelope_id, "x", extractor=BadExtractor())

    def test_missing_derived_artifact_does_not_remove_raw(self):
        result = self.engine.lazy_extract(self.receipt.envelope_id, "bytes")
        derived = self.engine.derived_dir / (self.receipt.envelope_id + ".json")
        derived.unlink()
        self.assertEqual(self.engine.verify_envelope(self.receipt.envelope_id).status, "INTEGRITY_VALID")
        self.assertTrue((self.root / self.load_manifest()["storage"]["object_key"]).exists())

    def test_recovery_registers_valid_manifest_after_index_loss(self):
        self.engine.metadata.database.unlink()
        self.engine.metadata = type(self.engine.metadata)(self.engine.index_dir / "epli.sqlite3")
        self.assertEqual(self.engine.recover_incomplete_seals(), 1)

    def test_source_authentication_is_not_inferred_from_hash(self):
        result = self.engine.verify_envelope(self.receipt.envelope_id)
        self.assertEqual(result.source_authentication_state, "UNKNOWN")
        self.assertEqual(result.status, "INTEGRITY_VALID")


if __name__ == "__main__":
    unittest.main()

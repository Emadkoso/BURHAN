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
        manifest = self.load_manifest()
        derived = self.engine.root / manifest["derivatives"]["artifact_ref"]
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

    def test_restore_rejects_manifest_checksum_tampering(self):
        manifest = self.load_manifest()
        manifest["source"]["source_id"] = "forged-source"
        self.save_manifest(manifest)
        with self.assertRaises(EPLIError):
            self.engine.restore_envelope(
                self.receipt.envelope_id,
                destination=self.root / "must-not-restore.bin"
            )

    def test_rebuild_rejects_manifest_checksum_tampering(self):
        manifest = self.load_manifest()
        manifest["source"]["source_id"] = "forged-source"
        self.save_manifest(manifest)

        self.engine.metadata.database.unlink()
        self.engine.metadata = type(self.engine.metadata)(
            self.engine.index_dir / "epli.sqlite3"
        )

        self.assertEqual(self.engine.rebuild_index(), 0)
        self.assertIsNone(
            self.engine.metadata.envelope_row(self.receipt.envelope_id)
        )

    def test_rebuild_index_rejects_forged_derived_span(self):
        self.engine.lazy_extract(self.receipt.envelope_id, "bytes")
        manifest = self.load_manifest()
        derived_path = self.engine.root / manifest["derivatives"]["artifact_ref"]
        derived = json.loads(derived_path.read_text(encoding="utf-8"))
        derived["spans"][0]["text"] = "forged text"
        derived_path.write_text(json.dumps(derived))

        self.engine.metadata.database.unlink()
        self.engine.metadata = type(self.engine.metadata)(
            self.engine.index_dir / "epli.sqlite3"
        )
        self.engine.rebuild_index()
        self.assertEqual(self.engine.search("forged text"), [])

    def test_rebuild_index_rejects_out_of_bounds_span(self):
        self.engine.lazy_extract(self.receipt.envelope_id, "bytes")
        manifest = self.load_manifest()
        derived_path = self.engine.root / manifest["derivatives"]["artifact_ref"]
        derived = json.loads(derived_path.read_text(encoding="utf-8"))

        corrupted_span_id = derived["spans"][0]["span_id"]
        derived["spans"][0]["byte_end"] = 10**9
        derived_path.write_text(json.dumps(derived))

        self.engine.rebuild_index()
        results = self.engine.search("bytes")

        self.assertNotIn(
            corrupted_span_id,
            {span["span_id"] for span in results}
        )
        self.assertTrue(results)

    def test_rebuild_transaction_failure_preserves_previous_index(self):
        import sqlite3

        original = self.engine.metadata.envelope_row(self.receipt.envelope_id)
        self.assertIsNotNone(original)

        with self.engine.metadata._connection() as db:
            db.execute("""
                CREATE TRIGGER reject_rebuild_insert
                BEFORE INSERT ON envelopes
                BEGIN
                    SELECT RAISE(ABORT, 'injected rebuild failure');
                END
            """)

        with self.assertRaises(sqlite3.IntegrityError):
            self.engine.metadata.rebuild_index(self.engine.manifests_dir)

        preserved = self.engine.metadata.envelope_row(self.receipt.envelope_id)
        self.assertEqual(preserved, original)


    def _rebuild_from_fresh_epli_index(self):
        self.engine.metadata.database.unlink()
        self.engine.metadata = type(self.engine.metadata)(
            self.engine.index_dir / "epli.sqlite3"
        )
        return self.engine.rebuild_index()

    def test_adversarial_extractor_version_mixing(self):
        from burhan_epli.extractors import Utf8TextExtractor

        class VersionTwoExtractor:
            extractor_id = "epli.utf8-text"
            version = "2.0.0"

            def extract(self, raw, query):
                spans = Utf8TextExtractor().extract(raw, query)
                for i, span in enumerate(spans):
                    span["extractor_id"] = self.extractor_id
                    span["extractor_version"] = self.version
                    span["span_id"] = "v2-" + str(i)
                return spans

        self.engine.lazy_extract(self.receipt.envelope_id, "bytes")
        self.engine.lazy_extract(
            self.receipt.envelope_id,
            "bytes",
            extractor=VersionTwoExtractor()
        )

        manifest = self.load_manifest()
        manifest = self.load_manifest()
        derived_path = self.engine.root / manifest["derivatives"]["artifact_ref"]
        derived = json.loads(derived_path.read_text(encoding="utf-8"))

        expected = (
            manifest["ingestion"]["extractor_id"],
            manifest["ingestion"]["extractor_version"]
        )
        identities = {
            (span["extractor_id"], span["extractor_version"])
            for span in derived["spans"]
        }

        self.assertEqual(identities, {expected})

    def test_adversarial_rebuild_rejects_forged_span_version(self):
        self.engine.lazy_extract(self.receipt.envelope_id, "bytes")

        manifest = self.load_manifest()
        derived_path = self.engine.root / manifest["derivatives"]["artifact_ref"]
        derived = json.loads(derived_path.read_text(encoding="utf-8"))
        forged_id = derived["spans"][0]["span_id"]
        derived["spans"][0]["extractor_version"] = "999.0.0"
        derived_path.write_text(json.dumps(derived))

        self._rebuild_from_fresh_epli_index()
        results = self.engine.search("bytes")

        self.assertNotIn(
            forged_id,
            {span["span_id"] for span in results}
        )

    def test_adversarial_rebuild_rejects_forged_artifact_identity(self):
        self.engine.lazy_extract(self.receipt.envelope_id, "bytes")

        manifest = self.load_manifest()
        derived_path = self.engine.root / manifest["derivatives"]["artifact_ref"]
        derived = json.loads(derived_path.read_text(encoding="utf-8"))
        derived["extractor_id"] = "forged.extractor"
        derived_path.write_text(json.dumps(derived))

        self._rebuild_from_fresh_epli_index()
        self.assertEqual(self.engine.search("bytes"), [])

    def test_adversarial_rebuild_rejects_manifest_version_mismatch(self):
        self.engine.lazy_extract(self.receipt.envelope_id, "bytes")

        manifest = self.load_manifest()
        manifest["ingestion"]["extractor_version"] = "999.0.0"
        self.save_manifest(manifest, reseal=True)

        self._rebuild_from_fresh_epli_index()
        self.assertEqual(self.engine.search("bytes"), [])


if __name__ == "__main__":

    unittest.main()

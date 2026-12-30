"""Independent EPLI engine. Raw bytes are authoritative; derivatives are disposable."""
import hashlib
import json
import os
import shutil
import uuid
from pathlib import Path

from .extractors import Utf8TextExtractor
from .manifest import SCHEMA, canonical_json, manifest_checksum, seal_manifest, utc_now, validate_manifest
from .models import ArchiveReceipt, EnvelopeReceipt, EnvelopeVerification, ExtractionResult, RestoreReceipt
from .stores import MetadataStore, atomic_write


class EPLIError(Exception):
    pass


class EPLIEngine:
    def __init__(self, root, *, max_object_bytes=25 * 1024 * 1024):
        self.root = Path(root).expanduser().resolve()
        self.max_object_bytes = int(max_object_bytes)
        self.raw_dir = self.root / "raw" / "sha256"
        self.manifests_dir = self.root / "manifests"
        self.index_dir = self.root / "indexes"
        self.derived_dir = self.root / "derived" / "spans"
        self.archive_dir = self.root / "archive" / "sha256"
        self.audit_dir = self.root / "audit"
        for path in (self.raw_dir, self.manifests_dir, self.index_dir, self.derived_dir, self.archive_dir, self.audit_dir):
            path.mkdir(parents=True, exist_ok=True)
        self.metadata = MetadataStore(self.index_dir / "epli.sqlite3")

    @staticmethod
    def _digest(raw):
        return hashlib.sha256(raw).hexdigest()

    def _raw_path(self, digest):
        return self.raw_dir / digest[:2] / (digest + ".bin")

    def _manifest_path(self, envelope_id):
        if not envelope_id or Path(envelope_id).name != envelope_id or "/" in envelope_id or "\\" in envelope_id:
            raise ValueError("unsafe envelope_id")
        return self.manifests_dir / (envelope_id + ".json")

    def _load_manifest(self, envelope_id):
        path = self._manifest_path(envelope_id)
        try:
            manifest = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError as exc:
            raise EPLIError("manifest not found") from exc
        validate_manifest(manifest)
        return manifest, path

    def _audit(self, envelope_id, event, details=None):
        self.metadata.audit(envelope_id, event, utc_now(), details or {})

    def seal_envelope(self, raw_bytes, *, source, media_type="application/octet-stream",
                      media_type_version="1", encoding=None, retention_policy=None,
                      ingestion_method="direct-bytes", extractor=None):
        if not isinstance(raw_bytes, (bytes, bytearray, memoryview)):
            raise TypeError("raw_bytes must be bytes-like")
        raw = bytes(raw_bytes)
        if len(raw) > self.max_object_bytes:
            raise ValueError("object exceeds configured max_object_bytes")
        digest = self._digest(raw)
        envelope_id = str(uuid.uuid4())
        object_path = self._raw_path(digest)
        manifest_path = self._manifest_path(envelope_id)
        now = utc_now()
        manifest = {
            "schema": SCHEMA,
            "envelope_id": envelope_id,
            "content": {"sha256": digest, "size_bytes": len(raw), "media_type": media_type,
                        "media_type_version": str(media_type_version), "encoding": encoding},
            "source": {"source_id": source.source_id, "source_event_id": source.source_event_id,
                       "source_uri": source.source_uri, "source_version": source.source_version,
                       "authentication_state": source.authentication_state,
                       "authentication_ref": source.authentication_ref},
            "ingestion": {"ingested_at": now, "ingestion_method": ingestion_method,
                          "extractor_id": getattr(extractor, "extractor_id", None),
                          "extractor_version": getattr(extractor, "version", None)},
            "retention": {"policy_id": (retention_policy or {}).get("policy_id", "unspecified"),
                          "retain_until": (retention_policy or {}).get("retain_until"),
                          "legal_hold": bool((retention_policy or {}).get("legal_hold", False)),
                          "deletion_requires_approval": True},
            "derivatives": {"span_ids": [], "summary_ids": [], "embedding_ids": []},
            "storage": {"backend": "local-filesystem", "object_key": str(object_path.relative_to(self.root)),
                        "state": "SEALING", "archive_ref": None},
            "integrity": {"raw_hash_verified": False, "manifest_sha256": None,
                          "manifest_authentication": "UNSIGNED", "manifest_signature_ref": None,
                          "last_verified_at": None},
        }
        try:
            if not object_path.exists():
                atomic_write(object_path, raw, exclusive=True)
            persisted = object_path.read_bytes()
            if len(persisted) != len(raw) or self._digest(persisted) != digest:
                raise EPLIError("raw object verification failed after write")
            manifest["storage"]["state"] = "AVAILABLE"
            manifest["integrity"]["raw_hash_verified"] = True
            manifest["integrity"]["last_verified_at"] = utc_now()
            seal_manifest(manifest)
            atomic_write(manifest_path, canonical_json(manifest), exclusive=True)
            self.metadata.register(manifest, manifest_path)
            self._audit(envelope_id, "ENVELOPE_SEALED", {"content_sha256": digest, "size_bytes": len(raw)})
        except Exception:
            self._audit(envelope_id, "SEAL_FAILED", {"content_sha256": digest})
            raise
        return EnvelopeReceipt(envelope_id, digest, len(raw), "AVAILABLE", manifest["integrity"]["manifest_sha256"])

    def verify_envelope(self, envelope_id, *, verify_raw=True, verify_manifest=True):
        details = []
        try:
            manifest, _ = self._load_manifest(envelope_id)
        except (EPLIError, ValueError, TypeError, json.JSONDecodeError) as exc:
            return EnvelopeVerification(envelope_id, "MANIFEST_INVALID", None, False, "UNKNOWN", (str(exc),))
        checksum_ok = manifest_checksum(manifest) == manifest["integrity"].get("manifest_sha256")
        if verify_manifest and not checksum_ok:
            details.append("manifest checksum mismatch")
        raw_ok = None
        if verify_raw:
            raw_path = (self.root / manifest["storage"]["object_key"]).resolve()
            if self.root not in raw_path.parents:
                return EnvelopeVerification(envelope_id, "MANIFEST_INVALID", None, checksum_ok, manifest["source"]["authentication_state"], ("unsafe object path",))
            try:
                raw = raw_path.read_bytes()
                raw_ok = len(raw) == manifest["content"]["size_bytes"] and self._digest(raw) == manifest["content"]["sha256"]
            except OSError:
                raw_ok = False
            if not raw_ok:
                details.append("raw object missing or hash/size mismatch")
        if verify_manifest and not checksum_ok:
            status = "MANIFEST_CHECKSUM_MISMATCH"
        elif verify_raw and raw_ok is False:
            status = "RAW_MISSING_OR_CORRUPT"
        else:
            status = "INTEGRITY_VALID"
        return EnvelopeVerification(envelope_id, status, raw_ok, checksum_ok,
                                     manifest["source"]["authentication_state"], tuple(details))

    def lazy_extract(self, envelope_id, query, *, extractor=None):
        extractor = extractor or Utf8TextExtractor()
        verification = self.verify_envelope(envelope_id)
        if verification.status != "INTEGRITY_VALID":
            raise EPLIError("refusing extraction from an unverified envelope: " + verification.status)
        manifest, _ = self._load_manifest(envelope_id)
        raw_path = (self.root / manifest["storage"]["object_key"]).resolve()
        raw = raw_path.read_bytes()
        extractor_id = getattr(extractor, "extractor_id", None)
        extractor_version = getattr(extractor, "version", None)
        if not extractor_id or not extractor_version:
            raise EPLIError("extractor must declare a stable id and version")
        spans = extractor.extract(raw, query)
        for span in spans:
            if span.get("extractor_id") != extractor_id or span.get("extractor_version") != extractor_version:
                raise EPLIError("span extractor identity/version does not match the active extractor")
            if span["source_sha256"] != manifest["content"]["sha256"]:
                raise EPLIError("extractor returned a span for a different source")
            if span["byte_start"] < 0 or span["byte_end"] > len(raw) or span["byte_start"] >= span["byte_end"]:
                raise EPLIError("extractor returned invalid byte offsets")
            selected = raw[span["byte_start"]:span["byte_end"]]
            if hashlib.sha256(selected).hexdigest() != span["span_sha256"] or selected.decode("utf-8") != span["text"]:
                raise EPLIError("span does not match the source byte range")
        known_ids = set(manifest["derivatives"]["span_ids"])
        manifest["derivatives"]["span_ids"].extend(s["span_id"] for s in spans if s["span_id"] not in known_ids)
        manifest["ingestion"]["extractor_id"] = extractor.extractor_id
        manifest["ingestion"]["extractor_version"] = extractor.version
        seal_manifest(manifest)
        derived_path = self.derived_dir / (envelope_id + ".json")
        existing_spans = []
        if derived_path.is_file():
            try:
                prior = json.loads(derived_path.read_text(encoding="utf-8"))
                if prior.get("source_sha256") == manifest["content"]["sha256"]:
                    existing_spans = prior.get("spans", [])
            except (OSError, ValueError, TypeError):
                existing_spans = []
        merged = {item["span_id"]: item for item in existing_spans if "span_id" in item}
        merged.update({item["span_id"]: item for item in spans})
        all_spans = list(merged.values())
        # Persist disposable derivatives before publishing manifest references.
        atomic_write(derived_path, canonical_json({"envelope_id": envelope_id, "source_sha256": manifest["content"]["sha256"], "extractor_id": extractor.extractor_id, "extractor_version": extractor.version, "spans": all_spans}))
        _, manifest_path = self._load_manifest(envelope_id)
        atomic_write(manifest_path, canonical_json(manifest))
        self.metadata.add_spans(envelope_id, spans)
        self._audit(envelope_id, "LAZY_EXTRACT", {"query": query, "span_count": len(spans), "extractor_version": extractor.version})
        return ExtractionResult(envelope_id, "FOUND" if spans else "NOT_FOUND_IN_EXTRACTED_VIEW",
                                 tuple(spans), extractor.extractor_id, extractor.version)

    def restore_envelope(self, envelope_id, *, destination=None):
        manifest, _ = self._load_manifest(envelope_id)
        expected_digest = manifest["content"]["sha256"]
        expected_size = manifest["content"]["size_bytes"]
        candidates = [self.root / manifest["storage"]["object_key"]]
        archive_ref = manifest["storage"].get("archive_ref")
        if archive_ref:
            candidates.append(self.root / archive_ref)
        raw = None
        source_path = None
        for candidate in candidates:
            resolved = candidate.resolve()
            if self.root not in resolved.parents:
                raise EPLIError("unsafe restore source path")
            try:
                candidate_bytes = resolved.read_bytes()
            except OSError:
                continue
            if len(candidate_bytes) == expected_size and self._digest(candidate_bytes) == expected_digest:
                raw, source_path = candidate_bytes, resolved
                break
        if raw is None:
            raise EPLIError("no available raw/archive object passed integrity verification")
        digest = expected_digest
        target = Path(destination).expanduser().resolve() if destination else self._raw_path(digest)
        if destination is None:
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                try:
                    current = target.read_bytes()
                except OSError:
                    current = b""
                if len(current) != len(raw) or self._digest(current) != digest:
                    atomic_write(target, raw)
            else:
                atomic_write(target, raw, exclusive=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            atomic_write(target, raw)
        restored = target.read_bytes()
        if self._digest(restored) != digest or len(restored) != len(raw):
            raise EPLIError("restored bytes failed post-write verification")
        self._audit(envelope_id, "ENVELOPE_RESTORED", {"destination": str(target), "content_sha256": digest})
        return RestoreReceipt(envelope_id, str(target), digest, len(restored), True)

    def archive_envelope(self, envelope_id, *, archive_backend=None, policy=None):
        if archive_backend not in (None, "local-filesystem"):
            raise NotImplementedError("only the local-filesystem archive backend is implemented")
        manifest, manifest_path = self._load_manifest(envelope_id)
        verification = self.verify_envelope(envelope_id)
        if verification.status != "INTEGRITY_VALID":
            raise EPLIError("cannot archive an unverified envelope")
        source = (self.root / manifest["storage"]["object_key"]).resolve()
        raw = source.read_bytes()
        digest = self._digest(raw)
        archive_path = self.archive_dir / digest[:2] / (digest + ".bin")
        if not archive_path.exists():
            atomic_write(archive_path, raw, exclusive=True)
        archived = archive_path.read_bytes()
        if self._digest(archived) != digest or len(archived) != len(raw):
            raise EPLIError("archive copy verification failed")
        manifest["storage"]["archive_ref"] = str(archive_path.relative_to(self.root))
        manifest["storage"]["state"] = "ARCHIVED"
        seal_manifest(manifest)
        atomic_write(manifest_path, canonical_json(manifest))
        self._audit(envelope_id, "ENVELOPE_ARCHIVED", {"archive_ref": manifest["storage"]["archive_ref"], "policy": policy or {}})
        return ArchiveReceipt(envelope_id, str(archive_path), digest, True)

    def rebuild_index(self):
        count = self.metadata.rebuild_index(self.manifests_dir)
        self._audit(None, "INDEX_REBUILT", {"manifest_count": count})
        return count

    def search(self, query, *, limit=10):
        return self.metadata.search_spans(query, limit=limit)

    def recover_incomplete_seals(self):
        """Conservative recovery: register only manifests whose raw bytes verify."""
        recovered = 0
        for path in sorted(self.manifests_dir.glob("*.json")):
            try:
                manifest = json.loads(path.read_text(encoding="utf-8"))
                validate_manifest(manifest)
                if manifest.get("storage", {}).get("state") not in {"AVAILABLE", "ARCHIVED"}:
                    continue
                env_id = manifest["envelope_id"]
                if self.metadata.envelope_row(env_id):
                    continue
                result = self.verify_envelope(env_id)
                if result.status == "INTEGRITY_VALID":
                    self.metadata.register(manifest, path)
                    self._audit(env_id, "RECOVERY_REGISTERED", {})
                    recovered += 1
            except (OSError, ValueError, KeyError, TypeError):
                continue
        return recovered

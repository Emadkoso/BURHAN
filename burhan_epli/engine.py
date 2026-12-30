
"""Independent EPLI engine. Raw bytes are authoritative; derivatives are disposable."""
import hashlib
import json
import uuid
from pathlib import Path

from .extractors import Utf8TextExtractor
from .manifest import (
    SCHEMA, canonical_json, manifest_checksum, seal_manifest,
    utc_now, validate_manifest,
)
from .models import (
    ArchiveReceipt, EnvelopeReceipt, EnvelopeVerification,
    ExtractionResult, RestoreReceipt,
)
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

        for path in (
            self.raw_dir, self.manifests_dir, self.index_dir,
            self.derived_dir, self.archive_dir, self.audit_dir,
        ):
            path.mkdir(parents=True, exist_ok=True)

        self.metadata = MetadataStore(self.index_dir / "epli.sqlite3")

    @staticmethod
    def _digest(raw):
        return hashlib.sha256(raw).hexdigest()

    def _inside_root(self, path):
        resolved = Path(path).resolve()
        return resolved != self.root and self.root in resolved.parents

    def _safe_relative_path(self, relative, *, base=None):
        if not isinstance(relative, str) or not relative:
            raise EPLIError("invalid storage path")

        candidate = (self.root / relative).resolve()
        if not self._inside_root(candidate):
            raise EPLIError("storage path escapes EPLI root")

        if base is not None:
            base_path = Path(base).resolve()
            if candidate != base_path and base_path not in candidate.parents:
                raise EPLIError("storage path escapes permitted directory")

        return candidate

    def _raw_path(self, digest):
        if (
            not isinstance(digest, str)
            or len(digest) != 64
            or any(c not in "0123456789abcdef" for c in digest)
        ):
            raise ValueError("invalid SHA-256 digest")
        return self.raw_dir / digest[:2] / (digest + ".bin")

    def _manifest_path(self, envelope_id):
        if (
            not isinstance(envelope_id, str)
            or not envelope_id
            or Path(envelope_id).name != envelope_id
            or "/" in envelope_id
            or "\\" in envelope_id
        ):
            raise ValueError("unsafe envelope_id")
        return self.manifests_dir / (envelope_id + ".json")

    def _load_manifest(self, envelope_id):
        path = self._manifest_path(envelope_id)
        try:
            manifest = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError as exc:
            raise EPLIError("manifest not found") from exc
        except (OSError, json.JSONDecodeError) as exc:
            raise EPLIError("manifest cannot be read") from exc

        validate_manifest(manifest)
        if manifest["envelope_id"] != envelope_id:
            raise EPLIError("manifest envelope identity mismatch")

        return manifest, path

    def _audit(self, envelope_id, event, details=None):
        self.metadata.audit(envelope_id, event, utc_now(), details or {})

    def _read_verified_raw(self, manifest):
        path = self._safe_relative_path(manifest["storage"]["object_key"])
        raw = path.read_bytes()

        if (
            len(raw) != manifest["content"]["size_bytes"]
            or self._digest(raw) != manifest["content"]["sha256"]
        ):
            raise EPLIError("raw object failed integrity verification")

        return raw

    def seal_envelope(
        self, raw_bytes, *, source, media_type="application/octet-stream",
        media_type_version="1", encoding=None, retention_policy=None,
        ingestion_method="direct-bytes", extractor=None,
    ):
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
        retention_policy = retention_policy or {}

        manifest = {
            "schema": SCHEMA,
            "envelope_id": envelope_id,
            "content": {
                "sha256": digest,
                "size_bytes": len(raw),
                "media_type": media_type,
                "media_type_version": str(media_type_version),
                "encoding": encoding,
            },
            "source": {
                "source_id": source.source_id,
                "source_event_id": source.source_event_id,
                "source_uri": source.source_uri,
                "source_version": source.source_version,
                "authentication_state": source.authentication_state,
                "authentication_ref": source.authentication_ref,
            },
            "ingestion": {
                "ingested_at": now,
                "ingestion_method": ingestion_method,
                "extractor_id": getattr(extractor, "extractor_id", None),
                "extractor_version": getattr(extractor, "version", None),
            },
            "retention": {
                "policy_id": retention_policy.get("policy_id", "unspecified"),
                "retain_until": retention_policy.get("retain_until"),
                "legal_hold": bool(retention_policy.get("legal_hold", False)),
                "deletion_requires_approval": True,
            },
            "derivatives": {
                "span_ids": [],
                "summary_ids": [],
                "embedding_ids": [],
                "artifact_ref": None,
            },
            "storage": {
                "backend": "local-filesystem",
                "object_key": str(object_path.relative_to(self.root)),
                "state": "SEALING",
                "archive_ref": None,
            },
            "integrity": {
                "raw_hash_verified": False,
                "manifest_sha256": None,
                "manifest_authentication": "UNSIGNED",
                "manifest_signature_ref": None,
                "last_verified_at": None,
            },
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
            self._audit(
                envelope_id, "ENVELOPE_SEALED",
                {"content_sha256": digest, "size_bytes": len(raw)},
            )
        except Exception:
            try:
                self._audit(
                    envelope_id, "SEAL_FAILED",
                    {"content_sha256": digest},
                )
            except Exception:
                pass
            raise

        return EnvelopeReceipt(
            envelope_id, digest, len(raw), "AVAILABLE",
            manifest["integrity"]["manifest_sha256"],
        )

    def verify_envelope(self, envelope_id, *, verify_raw=True, verify_manifest=True):
        try:
            manifest, _ = self._load_manifest(envelope_id)
        except (EPLIError, ValueError, TypeError, KeyError) as exc:
            return EnvelopeVerification(
                envelope_id, "MANIFEST_INVALID", None, False,
                "UNKNOWN", (str(exc),),
            )

        checksum_ok = (
            manifest_checksum(manifest)
            == manifest["integrity"].get("manifest_sha256")
        )

        details = []
        if verify_manifest and not checksum_ok:
            details.append("manifest checksum mismatch")

        raw_ok = None
        if verify_raw:
            try:
                self._read_verified_raw(manifest)
                raw_ok = True
            except (OSError, EPLIError, ValueError, TypeError, KeyError):
                raw_ok = False
                details.append("raw object missing, unsafe, or corrupt")

        if verify_manifest and not checksum_ok:
            status = "MANIFEST_CHECKSUM_MISMATCH"
        elif verify_raw and raw_ok is False:
            status = "RAW_MISSING_OR_CORRUPT"
        else:
            status = "INTEGRITY_VALID"

        return EnvelopeVerification(
            envelope_id, status, raw_ok, checksum_ok,
            manifest["source"]["authentication_state"], tuple(details),
        )

    def _load_current_artifact(self, manifest):
        """Load the manifest-selected artifact, or a legacy artifact."""
        artifact_ref = manifest.get("derivatives", {}).get("artifact_ref")

        if artifact_ref:
            path = self._safe_relative_path(
                artifact_ref, base=self.derived_dir
            )
        else:
            # Backward compatibility for pre-generation EPLI artifacts.
            path = self.derived_dir / (manifest["envelope_id"] + ".json")

        if not path.is_file():
            return None

        try:
            artifact = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            return None

        return artifact if isinstance(artifact, dict) else None

    def lazy_extract(self, envelope_id, query, *, extractor=None):
        extractor = extractor or Utf8TextExtractor()

        extractor_id = getattr(extractor, "extractor_id", None)
        extractor_version = getattr(extractor, "version", None)
        if not isinstance(extractor_id, str) or not extractor_id:
            raise EPLIError("extractor must declare a stable id")
        if not isinstance(extractor_version, str) or not extractor_version:
            raise EPLIError("extractor must declare a stable version")

        verification = self.verify_envelope(envelope_id)
        if verification.status != "INTEGRITY_VALID":
            raise EPLIError(
                "refusing extraction from an unverified envelope: "
                + verification.status
            )

        manifest, manifest_path = self._load_manifest(envelope_id)
        if manifest_checksum(manifest) != manifest["integrity"].get("manifest_sha256"):
            raise EPLIError("manifest checksum mismatch")

        raw = self._read_verified_raw(manifest)
        source_digest = manifest["content"]["sha256"]

        spans = extractor.extract(raw, query)
        if not isinstance(spans, list):
            raise EPLIError("extractor must return a list of spans")

        validated = []
        seen = set()

        for span in spans:
            if not isinstance(span, dict):
                raise EPLIError("extractor returned a malformed span")

            span_id = span.get("span_id")
            start = span.get("byte_start")
            end = span.get("byte_end")
            text = span.get("text")
            span_digest = span.get("span_sha256")

            if not isinstance(span_id, str) or not span_id or span_id in seen:
                raise EPLIError("extractor returned a missing or duplicate span_id")
            if span.get("extractor_id") != extractor_id:
                raise EPLIError("span extractor_id does not match active extractor")
            if span.get("extractor_version") != extractor_version:
                raise EPLIError("span extractor_version does not match active extractor")
            if span.get("source_sha256") != source_digest:
                raise EPLIError("span refers to a different source")
            if type(start) is not int or type(end) is not int:
                raise EPLIError("span offsets must be integers")
            if start < 0 or end <= start or end > len(raw):
                raise EPLIError("extractor returned invalid byte offsets")
            if not isinstance(text, str) or not isinstance(span_digest, str):
                raise EPLIError("span text or digest is invalid")

            selected = raw[start:end]
            try:
                decoded = selected.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise EPLIError("span does not select valid UTF-8") from exc

            if decoded != text or self._digest(selected) != span_digest:
                raise EPLIError("span does not match its source byte range")

            validated.append(dict(span))
            seen.add(span_id)

        old_identity = (
            manifest["ingestion"].get("extractor_id"),
            manifest["ingestion"].get("extractor_version"),
        )
        new_identity = (extractor_id, extractor_version)

        previous = self._load_current_artifact(manifest)
        previous_spans = []

        # Preserve previous queries only when the extractor identity is unchanged.
        if old_identity == new_identity and previous:
            if (
                previous.get("envelope_id") == envelope_id
                and previous.get("source_sha256") == source_digest
                and previous.get("extractor_id") == extractor_id
                and previous.get("extractor_version") == extractor_version
                and isinstance(previous.get("spans"), list)
            ):
                previous_spans = previous["spans"]

        merged = {}
        for item in previous_spans:
            if (
                isinstance(item, dict)
                and isinstance(item.get("span_id"), str)
                and item.get("extractor_id") == extractor_id
                and item.get("extractor_version") == extractor_version
            ):
                merged[item["span_id"]] = item

        for item in validated:
            merged[item["span_id"]] = item

        all_spans = list(merged.values())

        # A unique immutable generation prevents overwriting the artifact
        # currently referenced by the committed manifest.
        generation = uuid.uuid4().hex
        generation_dir = self.derived_dir / envelope_id
        generation_path = generation_dir / (generation + ".json")
        generation_ref = str(generation_path.relative_to(self.root))

        artifact = {
            "schema": "burhan.epli.spans.v1",
            "generation": generation,
            "envelope_id": envelope_id,
            "source_sha256": source_digest,
            "extractor_id": extractor_id,
            "extractor_version": extractor_version,
            "spans": all_spans,
        }

        # Step 1: publish immutable artifact.
        atomic_write(
            generation_path, canonical_json(artifact), exclusive=True
        )

        # Step 2: verify the just-written generation before referencing it.
        written = json.loads(generation_path.read_text(encoding="utf-8"))
        if written != artifact:
            raise EPLIError("derived generation failed read-back verification")

        # Step 3: prepare a new manifest without mutating the loaded object.
        new_manifest = json.loads(canonical_json(manifest).decode("utf-8"))
        new_manifest["derivatives"]["span_ids"] = [
            item["span_id"] for item in all_spans
        ]
        new_manifest["derivatives"]["artifact_ref"] = generation_ref
        new_manifest["ingestion"]["extractor_id"] = extractor_id
        new_manifest["ingestion"]["extractor_version"] = extractor_version
        seal_manifest(new_manifest)

        # Step 4: manifest publication is the commit point.
        atomic_write(manifest_path, canonical_json(new_manifest))

        # Step 5: update disposable index. A failure here is repairable by rebuild.
        self.metadata.replace_spans(envelope_id, all_spans)

        self._audit(
            envelope_id, "LAZY_EXTRACT",
            {
                "query": query,
                "span_count": len(validated),
                "total_span_count": len(all_spans),
                "extractor_id": extractor_id,
                "extractor_version": extractor_version,
                "generation": generation,
            },
        )

        return ExtractionResult(
            envelope_id,
            "FOUND" if validated else "NOT_FOUND_IN_EXTRACTED_VIEW",
            tuple(validated),
            extractor_id,
            extractor_version,
        )

    def restore_envelope(self, envelope_id, *, destination=None):
        manifest, _ = self._load_manifest(envelope_id)
        if manifest_checksum(manifest) != manifest["integrity"].get("manifest_sha256"):
            raise EPLIError("manifest checksum mismatch; refusing restore")

        expected_digest = manifest["content"]["sha256"]
        expected_size = manifest["content"]["size_bytes"]

        candidates = [
            manifest["storage"]["object_key"],
        ]
        archive_ref = manifest["storage"].get("archive_ref")
        if archive_ref:
            candidates.append(archive_ref)

        raw = None
        for relative in candidates:
            try:
                candidate = self._safe_relative_path(relative)
                candidate_bytes = candidate.read_bytes()
            except (OSError, EPLIError, ValueError):
                continue

            if (
                len(candidate_bytes) == expected_size
                and self._digest(candidate_bytes) == expected_digest
            ):
                raw = candidate_bytes
                break

        if raw is None:
            raise EPLIError("no raw/archive object passed integrity verification")

        target = (
            Path(destination).expanduser().resolve()
            if destination is not None
            else self._raw_path(expected_digest)
        )

        if destination is not None:
            target.parent.mkdir(parents=True, exist_ok=True)
            atomic_write(target, raw)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists():
                atomic_write(target, raw, exclusive=True)
            else:
                current = target.read_bytes()
                if (
                    len(current) != expected_size
                    or self._digest(current) != expected_digest
                ):
                    atomic_write(target, raw)

        restored = target.read_bytes()
        if len(restored) != expected_size or self._digest(restored) != expected_digest:
            raise EPLIError("restored bytes failed post-write verification")

        self._audit(
            envelope_id, "ENVELOPE_RESTORED",
            {"destination": str(target), "content_sha256": expected_digest},
        )

        return RestoreReceipt(
            envelope_id, str(target), expected_digest, len(restored), True
        )

    def archive_envelope(self, envelope_id, *, archive_backend=None, policy=None):
        if archive_backend not in (None, "local-filesystem"):
            raise NotImplementedError(
                "only the local-filesystem archive backend is implemented"
            )

        manifest, manifest_path = self._load_manifest(envelope_id)
        if manifest_checksum(manifest) != manifest["integrity"].get("manifest_sha256"):
            raise EPLIError("manifest checksum mismatch")

        verification = self.verify_envelope(envelope_id)
        if verification.status != "INTEGRITY_VALID":
            raise EPLIError("cannot archive an unverified envelope")

        raw = self._read_verified_raw(manifest)
        digest = self._digest(raw)
        archive_path = self.archive_dir / digest[:2] / (digest + ".bin")

        if not archive_path.exists():
            atomic_write(archive_path, raw, exclusive=True)

        archived = archive_path.read_bytes()
        if len(archived) != len(raw) or self._digest(archived) != digest:
            raise EPLIError("archive copy verification failed")

        new_manifest = json.loads(canonical_json(manifest).decode("utf-8"))
        new_manifest["storage"]["archive_ref"] = str(
            archive_path.relative_to(self.root)
        )
        new_manifest["storage"]["state"] = "ARCHIVED"
        seal_manifest(new_manifest)
        atomic_write(manifest_path, canonical_json(new_manifest))

        self._audit(
            envelope_id, "ENVELOPE_ARCHIVED",
            {
                "archive_ref": new_manifest["storage"]["archive_ref"],
                "policy": policy or {},
            },
        )

        return ArchiveReceipt(envelope_id, str(archive_path), digest, True)

    def rebuild_index(self):
        count = self.metadata.rebuild_index(self.manifests_dir)
        self._audit(None, "INDEX_REBUILT", {"manifest_count": count})
        return count

    def search(self, query, *, limit=10):
        return self.metadata.search_spans(query, limit=limit)

    def recover_incomplete_seals(self):
        """Register only manifests whose checksums and raw bytes verify."""
        recovered = 0

        for path in sorted(self.manifests_dir.glob("*.json")):
            try:
                manifest = json.loads(path.read_text(encoding="utf-8"))
                validate_manifest(manifest)

                envelope_id = manifest["envelope_id"]
                if path.stem != envelope_id:
                    continue
                if manifest.get("storage", {}).get("state") not in {
                    "AVAILABLE", "ARCHIVED"
                }:
                    continue
                if manifest_checksum(manifest) != manifest["integrity"].get(
                    "manifest_sha256"
                ):
                    continue
                if self.metadata.envelope_row(envelope_id):
                    continue

                result = self.verify_envelope(envelope_id)
                if result.status != "INTEGRITY_VALID":
                    continue

                self.metadata.register(manifest, path)
                self._audit(envelope_id, "RECOVERY_REGISTERED", {})
                recovered += 1

            except (OSError, ValueError, KeyError, TypeError, EPLIError):
                continue

        return recovered

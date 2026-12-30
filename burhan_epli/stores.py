
"""Filesystem object storage and SQLite metadata/index/audit stores."""
import hashlib
import json
import os
import sqlite3
import tempfile
from contextlib import contextmanager
from pathlib import Path

from .manifest import manifest_checksum, validate_manifest


def atomic_write(path, data, *, exclusive=False):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    if exclusive and path.exists():
        raise FileExistsError(str(path))

    fd, temp_name = tempfile.mkstemp(prefix=".epli-", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())

        if exclusive:
            os.link(temp_name, path)
            os.unlink(temp_name)
        else:
            os.replace(temp_name, path)

        try:
            dir_fd = os.open(str(path.parent), os.O_RDONLY)
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
        except OSError:
            pass

    except Exception:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise


class MetadataStore:
    def __init__(self, database):
        self.database = Path(database)
        self.database.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def connect(self):
        db = sqlite3.connect(str(self.database))
        db.row_factory = sqlite3.Row
        return db

    @contextmanager
    def _connection(self):
        db = self.connect()
        try:
            with db:
                yield db
        finally:
            db.close()

    def _initialize(self):
        with self._connection() as db:
            db.executescript("""
                PRAGMA journal_mode=WAL;
                PRAGMA synchronous=FULL;

                CREATE TABLE IF NOT EXISTS envelopes (
                    envelope_id TEXT PRIMARY KEY,
                    manifest_path TEXT NOT NULL,
                    content_sha256 TEXT NOT NULL,
                    source_id TEXT NOT NULL,
                    state TEXT NOT NULL,
                    ingested_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_envelopes_hash
                    ON envelopes(content_sha256);
                CREATE INDEX IF NOT EXISTS idx_envelopes_source
                    ON envelopes(source_id);

                CREATE TABLE IF NOT EXISTS spans (
                    span_id TEXT PRIMARY KEY,
                    envelope_id TEXT NOT NULL,
                    source_sha256 TEXT NOT NULL,
                    byte_start INTEGER NOT NULL,
                    byte_end INTEGER NOT NULL,
                    text TEXT NOT NULL,
                    span_sha256 TEXT NOT NULL,
                    extractor_id TEXT NOT NULL,
                    extractor_version TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_spans_envelope
                    ON spans(envelope_id);

                CREATE TABLE IF NOT EXISTS audit (
                    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    envelope_id TEXT,
                    event_type TEXT NOT NULL,
                    event_at TEXT NOT NULL,
                    details_json TEXT NOT NULL
                );
            """)

    def register(self, manifest, manifest_path):
        with self._connection() as db:
            db.execute(
                "INSERT INTO envelopes VALUES (?, ?, ?, ?, ?, ?)",
                (
                    manifest["envelope_id"],
                    str(manifest_path),
                    manifest["content"]["sha256"],
                    manifest["source"]["source_id"],
                    manifest["storage"]["state"],
                    manifest["ingestion"]["ingested_at"],
                ),
            )

    def audit(self, envelope_id, event_type, event_at, details):
        with self._connection() as db:
            db.execute(
                """
                INSERT INTO audit(
                    envelope_id, event_type, event_at, details_json
                ) VALUES (?, ?, ?, ?)
                """,
                (
                    envelope_id,
                    event_type,
                    event_at,
                    json.dumps(details, sort_keys=True),
                ),
            )

    @staticmethod
    def _span_tuple(envelope_id, span):
        return (
            span["span_id"],
            envelope_id,
            span["source_sha256"],
            span["byte_start"],
            span["byte_end"],
            span["text"],
            span["span_sha256"],
            span["extractor_id"],
            span["extractor_version"],
        )

    def add_spans(self, envelope_id, spans):
        """Compatibility method: insert/replace individual spans."""
        with self._connection() as db:
            db.executemany(
                """
                INSERT OR REPLACE INTO spans VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [self._span_tuple(envelope_id, span) for span in spans],
            )

    def replace_spans(self, envelope_id, spans):
        """Atomically replace the complete indexed view for one envelope."""
        rows = [self._span_tuple(envelope_id, span) for span in spans]

        with self._connection() as db:
            db.execute(
                "DELETE FROM spans WHERE envelope_id = ?",
                (envelope_id,),
            )
            db.executemany(
                """
                INSERT INTO spans VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )

    def search_spans(self, query, limit=10):
        with self._connection() as db:
            rows = db.execute(
                """
                SELECT * FROM spans
                WHERE instr(lower(text), lower(?)) > 0
                LIMIT ?
                """,
                (query, int(limit)),
            ).fetchall()

        return [dict(row) for row in rows]

    def _resolve_inside_root(self, root, relative):
        if not isinstance(relative, str) or not relative:
            raise ValueError("invalid relative path")

        root = Path(root).resolve()
        candidate = (root / relative).resolve()

        if candidate == root or root not in candidate.parents:
            raise ValueError("path escapes EPLI root")

        return candidate

    def _read_valid_artifact(
        self, *, root, manifests_dir, manifest, raw
    ):
        derivatives = manifest.get("derivatives", {})
        artifact_ref = derivatives.get("artifact_ref")

        if artifact_ref:
            artifact_path = self._resolve_inside_root(root, artifact_ref)
            derived_root = (Path(root) / "derived" / "spans").resolve()
            if artifact_path != derived_root and derived_root not in artifact_path.parents:
                return []
        else:
            # Legacy artifact support.
            artifact_path = (
                Path(manifests_dir).parent / "derived" / "spans"
                / (manifest["envelope_id"] + ".json")
            ).resolve()

        if not artifact_path.is_file():
            return []

        try:
            artifact = json.loads(artifact_path.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            return []

        if not isinstance(artifact, dict):
            return []

        envelope_id = manifest["envelope_id"]
        source_digest = manifest["content"]["sha256"]
        expected_id = manifest["ingestion"].get("extractor_id")
        expected_version = manifest["ingestion"].get("extractor_version")

        if artifact.get("envelope_id") != envelope_id:
            return []
        if artifact.get("source_sha256") != source_digest:
            return []
        if artifact.get("extractor_id") != expected_id:
            return []
        if artifact.get("extractor_version") != expected_version:
            return []

        spans = artifact.get("spans")
        declared_ids = derivatives.get("span_ids", [])

        if not isinstance(spans, list) or not isinstance(declared_ids, list):
            return []
        if any(not isinstance(item, str) for item in declared_ids):
            return []

        # The complete artifact must agree with the manifest. Do not accept
        # a partially valid collection from a mixed or forged generation.
        artifact_ids = []
        for span in spans:
            if not isinstance(span, dict):
                return []
            span_id = span.get("span_id")
            if not isinstance(span_id, str) or not span_id:
                return []
            artifact_ids.append(span_id)

        if len(set(artifact_ids)) != len(artifact_ids):
            return []
        if set(artifact_ids) != set(declared_ids):
            return []

        if spans and (not expected_id or not expected_version):
            return []

        accepted = []
        for span in spans:
            span_id = span["span_id"]
            start = span.get("byte_start")
            end = span.get("byte_end")
            text = span.get("text")
            span_digest = span.get("span_sha256")

            if span.get("extractor_id") != expected_id:
                return []
            if span.get("extractor_version") != expected_version:
                return []
            if span.get("source_sha256") != source_digest:
                return []

            # Reject an invalid span individually while preserving other
            # independently verified spans from the same artifact.
            if type(start) is not int or type(end) is not int:
                continue
            if start < 0 or end <= start or end > len(raw):
                continue
            if not isinstance(text, str) or not isinstance(span_digest, str):
                continue

            selected = raw[start:end]
            try:
                decoded = selected.decode("utf-8")
            except UnicodeDecodeError:
                continue

            if decoded != text:
                continue
            if hashlib.sha256(selected).hexdigest() != span_digest:
                continue

            accepted.append((
                span_id,
                envelope_id,
                source_digest,
                start,
                end,
                text,
                span_digest,
                expected_id,
                expected_version,
            ))

        return accepted

    def rebuild_index(self, manifests_dir):
        manifests_dir = Path(manifests_dir).resolve()
        root = manifests_dir.parent.resolve()

        envelope_rows = []
        span_rows = []

        for path in sorted(manifests_dir.glob("*.json")):
            try:
                manifest = json.loads(path.read_text(encoding="utf-8"))
                validate_manifest(manifest)

                if manifest_checksum(manifest) != manifest["integrity"].get(
                    "manifest_sha256"
                ):
                    continue

                envelope_id = manifest["envelope_id"]
                if path.stem != envelope_id:
                    continue

                content = manifest["content"]
                source = manifest["source"]
                storage = manifest["storage"]
                ingestion = manifest["ingestion"]

                object_path = self._resolve_inside_root(
                    root, storage["object_key"]
                )
                raw = object_path.read_bytes()

                digest = hashlib.sha256(raw).hexdigest()
                if len(raw) != content["size_bytes"]:
                    continue
                if digest != content["sha256"]:
                    continue

                # A valid envelope remains indexable even if its derivative
                # is missing, malformed, mixed-version, or forged.
                envelope_rows.append((
                    envelope_id,
                    str(path),
                    content["sha256"],
                    source["source_id"],
                    storage["state"],
                    ingestion["ingested_at"],
                ))

                span_rows.extend(
                    self._read_valid_artifact(
                        root=root,
                        manifests_dir=manifests_dir,
                        manifest=manifest,
                        raw=raw,
                    )
                )

            except (
                OSError, ValueError, KeyError, TypeError,
                UnicodeError, json.JSONDecodeError,
            ):
                continue

        # Both tables are replaced in one SQLite transaction. If any insert
        # fails, SQLite rolls back and the previous index remains available.
        with self._connection() as db:
            db.execute("DELETE FROM spans")
            db.execute("DELETE FROM envelopes")

            db.executemany(
                "INSERT INTO envelopes VALUES (?, ?, ?, ?, ?, ?)",
                envelope_rows,
            )
            db.executemany(
                "INSERT INTO spans VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                span_rows,
            )

        return len(envelope_rows)

    def envelope_row(self, envelope_id):
        with self._connection() as db:
            row = db.execute(
                "SELECT * FROM envelopes WHERE envelope_id = ?",
                (envelope_id,),
            ).fetchone()

        return dict(row) if row else None

"""Filesystem object storage and SQLite metadata/index/audit stores."""
import json
import os
import sqlite3
import tempfile
from contextlib import contextmanager
from pathlib import Path

from .manifest import validate_manifest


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
            # A hard-link publishes the completed temporary file without replacing
            # a concurrently-created destination (same-directory, same filesystem).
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
        db = sqlite3.connect(str(self.database, ))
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
                CREATE INDEX IF NOT EXISTS idx_envelopes_hash ON envelopes(content_sha256);
                CREATE INDEX IF NOT EXISTS idx_envelopes_source ON envelopes(source_id);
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
                CREATE INDEX IF NOT EXISTS idx_spans_envelope ON spans(envelope_id);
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
                (manifest["envelope_id"], str(manifest_path), manifest["content"]["sha256"],
                 manifest["source"]["source_id"], manifest["storage"]["state"], manifest["ingestion"]["ingested_at"]),
            )

    def audit(self, envelope_id, event_type, event_at, details):
        with self._connection() as db:
            db.execute(
                "INSERT INTO audit(envelope_id,event_type,event_at,details_json) VALUES(?,?,?,?)",
                (envelope_id, event_type, event_at, json.dumps(details, sort_keys=True)),
            )

    def add_spans(self, envelope_id, spans):
        with self._connection() as db:
            db.executemany(
                "INSERT OR REPLACE INTO spans VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [(s["span_id"], envelope_id, s["source_sha256"], s["byte_start"], s["byte_end"],
                  s["text"], s["span_sha256"], s["extractor_id"], s["extractor_version"]) for s in spans],
            )

    def search_spans(self, query, limit=10):
        with self._connection() as db:
            rows = db.execute(
                "SELECT * FROM spans WHERE instr(lower(text), lower(?)) > 0 LIMIT ?",
                (query, int(limit)),
            ).fetchall()
        return [dict(row) for row in rows]

    def rebuild_index(self, manifests_dir):
        manifests_dir = Path(manifests_dir)
        rebuilt = 0
        with self._connection() as db:
            db.execute("DELETE FROM envelopes")
            db.execute("DELETE FROM spans")
            for path in sorted(manifests_dir.glob("*.json")):
                try:
                    manifest = json.loads(path.read_text(encoding="utf-8"))
                    validate_manifest(manifest)
                    db.execute(
                        "INSERT INTO envelopes VALUES (?, ?, ?, ?, ?, ?)",
                        (manifest["envelope_id"], str(path), manifest["content"]["sha256"],
                         manifest["source"]["source_id"], manifest["storage"]["state"], manifest["ingestion"]["ingested_at"]),
                    )
                    derived_path = manifests_dir.parent / "derived" / "spans" / (manifest["envelope_id"] + ".json")
                    if derived_path.is_file():
                        try:
                            derived = json.loads(derived_path.read_text(encoding="utf-8"))
                            if derived.get("source_sha256") == manifest["content"]["sha256"]:
                                spans = derived.get("spans", [])
                                db.executemany(
                                    "INSERT OR REPLACE INTO spans VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                                    [(s["span_id"], manifest["envelope_id"], s["source_sha256"], s["byte_start"],
                                      s["byte_end"], s["text"], s["span_sha256"], s["extractor_id"],
                                      s["extractor_version"]) for s in spans],
                                )
                        except (OSError, ValueError, KeyError, TypeError):
                            pass
                    rebuilt += 1
                except (OSError, ValueError, KeyError, TypeError):
                    continue
        return rebuilt

    def envelope_row(self, envelope_id):
        with self._connection() as db:
            row = db.execute("SELECT * FROM envelopes WHERE envelope_id=?", (envelope_id,)).fetchone()
        return dict(row) if row else None

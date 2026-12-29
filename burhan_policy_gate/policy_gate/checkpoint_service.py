"""Independent SQLite-backed checkpoint reference service.

Run behind a TLS-terminating reverse proxy. This module deliberately does not
claim that a local deployment is an independent trust boundary.
"""
from __future__ import annotations

import hmac
import json
import os
import re
import sqlite3
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Mapping, Optional, Tuple
from urllib.parse import unquote, urlsplit

_SCHEMA = "burhan.receipt-checkpoint.v1"
_HASH = re.compile(r"^[0-9a-f]{64}$")
_MAX_BODY = 65536


class CheckpointRepository:
    """SQLite WAL repository with transactional monotonic compare-and-set."""

    def __init__(self, database: str) -> None:
        self.database = str(database)
        Path(self.database).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("PRAGMA synchronous=FULL")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS checkpoint_history (
                    tenant TEXT NOT NULL,
                    store_id TEXT NOT NULL,
                    sequence INTEGER NOT NULL,
                    head_hash TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    PRIMARY KEY (tenant, store_id, sequence)
                );
                CREATE TABLE IF NOT EXISTS checkpoint_heads (
                    tenant TEXT NOT NULL,
                    store_id TEXT NOT NULL,
                    sequence INTEGER NOT NULL,
                    head_hash TEXT NOT NULL,
                    PRIMARY KEY (tenant, store_id)
                );
                CREATE TRIGGER IF NOT EXISTS checkpoint_history_no_update
                BEFORE UPDATE ON checkpoint_history
                BEGIN SELECT RAISE(ABORT, 'immutable checkpoint history'); END;
                CREATE TRIGGER IF NOT EXISTS checkpoint_history_no_delete
                BEFORE DELETE ON checkpoint_history
                BEGIN SELECT RAISE(ABORT, 'immutable checkpoint history'); END;
            """)

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.database, timeout=10.0, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA busy_timeout=10000")
        db.execute("PRAGMA synchronous=FULL")
        return db

    @staticmethod
    def _validate(checkpoint: Any, store_id: str) -> dict[str, Any]:
        if not isinstance(checkpoint, dict):
            raise ValueError("invalid_checkpoint")
        seq = checkpoint.get("sequence")
        count = checkpoint.get("receipt_count")
        if (
            checkpoint.get("schema_version") != _SCHEMA
            or checkpoint.get("store_id") != store_id
            or isinstance(seq, bool) or not isinstance(seq, int) or seq < 0
            or isinstance(count, bool) or not isinstance(count, int) or count != seq
            or not isinstance(checkpoint.get("head_hash"), str)
            or not _HASH.fullmatch(checkpoint["head_hash"])
            or not isinstance(checkpoint.get("anchored_at"), str)
            or not checkpoint["anchored_at"] or len(checkpoint["anchored_at"]) > 100
        ):
            raise ValueError("invalid_checkpoint")
        return dict(checkpoint)

    def load(self, tenant: str, store_id: str) -> Optional[dict[str, Any]]:
        with self._connect() as db:
            row = db.execute(
                """SELECT h.payload FROM checkpoint_heads c
                   JOIN checkpoint_history h
                     ON h.tenant=c.tenant AND h.store_id=c.store_id
                    AND h.sequence=c.sequence
                   WHERE c.tenant=? AND c.store_id=?""",
                (tenant, store_id),
            ).fetchone()
        return json.loads(row["payload"]) if row else None

    def publish(
        self, tenant: str, store_id: str, checkpoint: Mapping[str, Any],
        expected_sequence: Optional[int],
    ) -> Tuple[Optional[dict[str, Any]], bool]:
        clean = self._validate(dict(checkpoint), store_id)
        canonical = json.dumps(clean, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        db = self._connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT sequence, head_hash FROM checkpoint_heads WHERE tenant=? AND store_id=?",
                (tenant, store_id),
            ).fetchone()
            current_seq = int(row["sequence"]) if row else None
            if current_seq != expected_sequence:
                db.rollback()
                return None, False
            if row:
                if clean["sequence"] < current_seq:
                    db.rollback()
                    return None, False
                if clean["sequence"] == current_seq:
                    same = hmac.compare_digest(clean["head_hash"], row["head_hash"])
                    if same:
                        existing = db.execute(
                            "SELECT payload FROM checkpoint_history WHERE tenant=? AND store_id=? AND sequence=?",
                            (tenant, store_id, current_seq),
                        ).fetchone()
                        db.commit()
                        return json.loads(existing["payload"]), True
                    db.rollback()
                    return None, False
            elif clean["sequence"] < 0:
                db.rollback()
                return None, False

            db.execute(
                "INSERT INTO checkpoint_history(tenant,store_id,sequence,head_hash,payload) VALUES(?,?,?,?,?)",
                (tenant, store_id, clean["sequence"], clean["head_hash"], canonical),
            )
            db.execute(
                """INSERT INTO checkpoint_heads(tenant,store_id,sequence,head_hash)
                   VALUES(?,?,?,?) ON CONFLICT(tenant,store_id)
                   DO UPDATE SET sequence=excluded.sequence, head_hash=excluded.head_hash""",
                (tenant, store_id, clean["sequence"], clean["head_hash"]),
            )
            db.commit()
            return clean, True
        except sqlite3.IntegrityError:
            db.rollback()
            return None, False
        finally:
            db.close()


def make_handler(repository: CheckpointRepository, tenant_tokens: Mapping[str, str]):
    if not tenant_tokens or any(
        not isinstance(k, str) or not k or not isinstance(v, str) or len(v.encode("utf-8")) < 32
        for k, v in tenant_tokens.items()
    ):
        raise ValueError("each tenant requires a unique token of at least 32 bytes")
    token_map = dict(tenant_tokens)\n    if len(set(token_map.values())) != len(token_map):\n        raise ValueError("tenant tokens must be unique")

    class Handler(BaseHTTPRequestHandler):
        server_version = "BURHANCheckpoint/1"
        sys_version = ""

        def log_message(self, fmt: str, *args: Any) -> None:
            # Never log headers, URLs containing identifiers, or request bodies.
            return

        def _send(self, status: int, payload: Any = None) -> None:
            raw = b"" if payload is None else json.dumps(
                payload, sort_keys=True, separators=(",", ":")
            ).encode("utf-8")
            self.send_response(status)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            if payload is not None:
                self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            if raw:
                self.wfile.write(raw)

        def _tenant(self) -> Optional[str]:
            header = self.headers.get("Authorization", "")
            if not header.startswith("Bearer "):
                return None
            supplied = header[7:]
            if len(supplied) > 4096:
                return None
            match = None
            for tenant, expected in token_map.items():
                if hmac.compare_digest(supplied.encode("utf-8"), expected.encode("utf-8")):
                    match = tenant
            return match

        def _store_id(self) -> Optional[str]:
            parts = urlsplit(self.path)
            prefix = "/v1/checkpoints/"
            if not parts.path.startswith(prefix):
                return None
            raw = parts.path[len(prefix):]
            if not raw or "/" in raw:
                return None
            try:
                value = unquote(raw, errors="strict")
            except (UnicodeDecodeError, ValueError):
                return None
            if not value or len(value) > 200 or any(ord(c) < 32 for c in value):
                return None
            return value

        def do_GET(self) -> None:
            tenant = self._tenant()
            store_id = self._store_id()
            if tenant is None:
                self._send(401, {"error": "unauthorized"})
                return
            if store_id is None or urlsplit(self.path).query or urlsplit(self.path).fragment:
                self._send(400, {"error": "invalid_request"})
                return
            checkpoint = repository.load(tenant, store_id)
            if checkpoint is None:
                self._send(404)
            else:
                self._send(200, checkpoint)

        def do_POST(self) -> None:
            tenant = self._tenant()
            store_id = self._store_id()
            if tenant is None:
                self._send(401, {"error": "unauthorized"})
                return
            if store_id is None or urlsplit(self.path).query or urlsplit(self.path).fragment:
                self._send(400, {"error": "invalid_request"})
                return
            if self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower() != "application/json":
                self._send(415, {"error": "unsupported_media_type"})
                return
            length = self.headers.get("Content-Length")
            if not length or not length.isdigit() or int(length) > _MAX_BODY:
                self._send(413 if length and length.isdigit() else 400, {"error": "invalid_content_length"})
                return
            raw = self.rfile.read(int(length))
            if len(raw) != int(length):
                self._send(400, {"error": "invalid_body"})
                return
            try:
                payload = json.loads(raw.decode("utf-8"))
                if not isinstance(payload, dict) or set(payload) != {"expected_sequence", "checkpoint"}:
                    raise ValueError
                expected = payload["expected_sequence"]
                if expected is not None and (
                    isinstance(expected, bool) or not isinstance(expected, int) or expected < 0
                ):
                    raise ValueError
                clean = repository._validate(payload["checkpoint"], store_id)
            except (UnicodeDecodeError, json.JSONDecodeError, ValueError, TypeError):
                self._send(400, {"error": "invalid_checkpoint"})
                return
            stored, ok = repository.publish(tenant, store_id, clean, expected)
            if not ok or stored is None:
                self._send(409, {"error": "checkpoint_anchor_conflict"})
                return
            self._send(200, {"checkpoint": stored})

        def do_HEAD(self) -> None:
            self._send(405, {"error": "method_not_allowed"})

    return Handler


def serve(
    database: str, tenant_tokens: Mapping[str, str],
    host: str = "127.0.0.1", port: int = 8081,
) -> None:
    if host not in ("127.0.0.1", "::1", "localhost"):
        raise ValueError("bind loopback and terminate TLS at a separately configured reverse proxy")
    repo = CheckpointRepository(database)
    server = ThreadingHTTPServer((host, port), make_handler(repo, tenant_tokens))
    server.daemon_threads = True
    server.serve_forever()


def main() -> None:
    raw = os.environ.get("BURHAN_CHECKPOINT_TENANT_TOKENS_JSON", "")
    database = os.environ.get("BURHAN_CHECKPOINT_DB", "burhan-checkpoints.sqlite3")
    if not raw:
        raise SystemExit("BURHAN_CHECKPOINT_TENANT_TOKENS_JSON is required")
    try:
        tokens = json.loads(raw)
    except json.JSONDecodeError:
        raise SystemExit("BURHAN_CHECKPOINT_TENANT_TOKENS_JSON must be a JSON object")
    if not isinstance(tokens, dict):
        raise SystemExit("BURHAN_CHECKPOINT_TENANT_TOKENS_JSON must be a JSON object")
    serve(database, tokens)


if __name__ == "__main__":
    main()

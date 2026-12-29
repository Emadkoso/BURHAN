"""SQLite WAL append-only receipt persistence."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Any, Mapping, Optional

from .attestation import sign_receipt, verify_receipt


class IdempotencyConflict(ValueError):
    """An idempotency key was reused with a different request fingerprint."""


class ReceiptStore:
    def __init__(self, path: str, secret: bytes) -> None:
        self.path = str(path)
        self.secret = secret
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as db:
            with db:
                db.execute("PRAGMA journal_mode=WAL")
                db.execute("""
                    CREATE TABLE IF NOT EXISTS receipts (
                        receipt_id TEXT PRIMARY KEY,
                        decision TEXT NOT NULL,
                        policy_version TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        request_hash TEXT NOT NULL,
                        udt_trace_json TEXT NOT NULL,
                        replay_status TEXT NOT NULL,
                        attestation_valid INTEGER,
                        hmac_sig TEXT NOT NULL,
                        receipt_json TEXT NOT NULL
                    )
                """)
                columns = {row[1] for row in db.execute("PRAGMA table_info(receipts)")}
                if "idempotency_key_hash" not in columns:
                    db.execute("ALTER TABLE receipts ADD COLUMN idempotency_key_hash TEXT")
                if "idempotency_request_hash" not in columns:
                    db.execute("ALTER TABLE receipts ADD COLUMN idempotency_request_hash TEXT")
                db.execute("""
                    CREATE UNIQUE INDEX IF NOT EXISTS receipts_idempotency_key_unique
                    ON receipts(idempotency_key_hash)
                    WHERE idempotency_key_hash IS NOT NULL
                """)
                db.execute("""
                    CREATE TABLE IF NOT EXISTS receipt_store_metadata (
                        key TEXT PRIMARY KEY,
                        value TEXT NOT NULL
                    )
                """)
                db.execute(
                    "INSERT OR IGNORE INTO receipt_store_metadata(key, value) VALUES ('store_id', ?)",
                    (str(uuid.uuid4()),),
                )
                db.execute("""
                    CREATE TRIGGER IF NOT EXISTS receipt_store_metadata_no_update
                    BEFORE UPDATE ON receipt_store_metadata BEGIN
                        SELECT RAISE(ABORT, 'receipt store metadata is immutable');
                    END
                """)
                db.execute("""
                    CREATE TRIGGER IF NOT EXISTS receipt_store_metadata_no_delete
                    BEFORE DELETE ON receipt_store_metadata BEGIN
                        SELECT RAISE(ABORT, 'receipt store metadata is immutable');
                    END
                """)
                db.execute("""
                    CREATE TRIGGER IF NOT EXISTS receipts_no_update
                    BEFORE UPDATE ON receipts BEGIN
                        SELECT RAISE(ABORT, 'receipt store is append-only');
                    END
                """)
                db.execute("""
                    CREATE TRIGGER IF NOT EXISTS receipts_no_delete
                    BEFORE DELETE ON receipts BEGIN
                        SELECT RAISE(ABORT, 'receipt store is append-only');
                    END
                """)

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path, timeout=10.0)
        db.row_factory = sqlite3.Row
        return db

    @staticmethod
    def signed_fields(receipt: Mapping[str, Any]) -> dict[str, Any]:
        # Bind every public receipt field; exclude only recursive/internal fields.
        return {
            key: value for key, value in receipt.items()
            if key not in {"hmac_sig", "receipt_json", "integrity_valid"}
        }

    def save(self, receipt: Mapping[str, Any]) -> dict[str, Any]:
        data = dict(receipt)
        data["hmac_sig"] = sign_receipt(self.signed_fields(data), self.secret)
        data["receipt_json"] = json.dumps(
            data, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        )
        with closing(self._connect()) as db:
            with db:
                db.execute(
                    """INSERT INTO receipts
                    (receipt_id, decision, policy_version, created_at, request_hash,
                     udt_trace_json, replay_status, attestation_valid, hmac_sig, receipt_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        data["receipt_id"], data["decision"], data["policy_version"],
                        data["created_at"], data["request_hash"], data["udt_trace_json"],
                        data["replay_status"],
                        None if data.get("attestation_valid") is None else int(bool(data["attestation_valid"])),
                        data["hmac_sig"], data["receipt_json"],
                    ),
                )
        return data

    def get_idempotent(self, key_hash: str, request_hash: str) -> Optional[dict[str, Any]]:
        """Return a previously committed receipt, or reject key/payload mismatch."""
        with closing(self._connect()) as db:
            row = db.execute(
                "SELECT idempotency_request_hash, receipt_json FROM receipts WHERE idempotency_key_hash = ?",
                (key_hash,),
            ).fetchone()
        if row is None:
            return None
        if row["idempotency_request_hash"] != request_hash:
            raise IdempotencyConflict("idempotency_key_reused_with_different_request")
        data = json.loads(row["receipt_json"])
        data["integrity_valid"] = verify_receipt(
            self.signed_fields(data), data.get("hmac_sig", ""), self.secret
        )
        if not data["integrity_valid"]:
            raise RuntimeError("stored idempotency receipt integrity check failed")
        return data

    def save_idempotent(
        self, receipt: Mapping[str, Any], *, key_hash: str, request_hash: str
    ) -> dict[str, Any]:
        """Atomically create one receipt per key; identical retries replay it."""
        data = dict(receipt)
        data["hmac_sig"] = sign_receipt(self.signed_fields(data), self.secret)
        data["receipt_json"] = json.dumps(
            data, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        )
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                row = db.execute(
                    "SELECT idempotency_request_hash, receipt_json FROM receipts WHERE idempotency_key_hash = ?",
                    (key_hash,),
                ).fetchone()
                if row is not None:
                    if row["idempotency_request_hash"] != request_hash:
                        raise IdempotencyConflict("idempotency_key_reused_with_different_request")
                    replay = json.loads(row["receipt_json"])
                    if not verify_receipt(self.signed_fields(replay), replay.get("hmac_sig", ""), self.secret):
                        raise RuntimeError("stored idempotency receipt integrity check failed")
                    db.commit()
                    return replay
                db.execute(
                    """INSERT INTO receipts
                    (receipt_id, decision, policy_version, created_at, request_hash,
                     udt_trace_json, replay_status, attestation_valid, hmac_sig, receipt_json,
                     idempotency_key_hash, idempotency_request_hash)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        data["receipt_id"], data["decision"], data["policy_version"],
                        data["created_at"], data["request_hash"], data["udt_trace_json"],
                        data["replay_status"],
                        None if data.get("attestation_valid") is None else int(bool(data["attestation_valid"])),
                        data["hmac_sig"], data["receipt_json"], key_hash, request_hash,
                    ),
                )
                db.commit()
                return data
            except Exception:
                db.rollback()
                raise

    def get(self, receipt_id: str) -> Optional[dict[str, Any]]:
        with closing(self._connect()) as db:
            row = db.execute(
                "SELECT * FROM receipts WHERE receipt_id = ?", (receipt_id,)
            ).fetchone()
        if row is None:
            return None
        data = json.loads(row["receipt_json"])
        data["integrity_valid"] = verify_receipt(
            self.signed_fields(data), data.get("hmac_sig", ""), self.secret
        )
        return data

    def audit_snapshot(self, *, through_sequence: Optional[int] = None) -> dict[str, Any]:
        """Return a deterministic hash-chain summary for external anchoring.

        This is a local observation, not an external checkpoint. The caller must
        publish it to an independently controlled anchor to detect later rollback.
        """
        with closing(self._connect()) as db:
            meta = db.execute(
                "SELECT value FROM receipt_store_metadata WHERE key = 'store_id'"
            ).fetchone()
            if meta is None:
                raise RuntimeError("receipt store identity is missing")
            if through_sequence is not None:
                if isinstance(through_sequence, bool) or not isinstance(through_sequence, int) or through_sequence < 0:
                    raise ValueError("through_sequence must be a nonnegative integer")
                rows = db.execute(
                    "SELECT receipt_id, receipt_json FROM receipts ORDER BY rowid LIMIT ?",
                    (through_sequence,),
                ).fetchall()
            else:
                rows = db.execute(
                    "SELECT receipt_id, receipt_json FROM receipts ORDER BY rowid"
                ).fetchall()

        store_id = str(meta["value"])
        head = hashlib.sha256(
            ("BURHAN_POLICY_GATE_RECEIPT_CHAIN_V1:" + store_id).encode("utf-8")
        ).hexdigest()
        for sequence, row in enumerate(rows, start=1):
            receipt_hash = hashlib.sha256(row["receipt_json"].encode("utf-8")).hexdigest()
            item = json.dumps(
                {
                    "sequence": sequence,
                    "receipt_id": row["receipt_id"],
                    "receipt_sha256": receipt_hash,
                },
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
            head = hashlib.sha256(bytes.fromhex(head) + item).hexdigest()

        return {
            "schema_version": "burhan.receipt-checkpoint.v1",
            "store_id": store_id,
            "sequence": len(rows),
            "receipt_count": len(rows),
            "head_hash": head,
        }


    @contextmanager
    def anchor_commit_lock(self):
        """Serialize local writers while the current ledger head is externally anchored.

        The SQLite RESERVED write lock is process-wide for this database file.
        WAL readers remain available. The transaction is intentionally held
        across the bounded anchor request so another writer cannot advance the
        receipt ledger between snapshot creation and external acknowledgement.
        A process crash releases the SQLite lock automatically.
        """
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                yield
                db.commit()
            except Exception:
                db.rollback()
                raise

    def health(self) -> bool:
        try:
            with closing(self._connect()) as db:
                db.execute("SELECT 1 FROM receipts LIMIT 1").fetchone()
                mode = db.execute("PRAGMA journal_mode").fetchone()[0]
            return str(mode).lower() == "wal"
        except sqlite3.Error:
            return False

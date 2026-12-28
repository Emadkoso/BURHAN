"""SQLite WAL append-only receipt persistence."""
from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any, Mapping, Optional

from .attestation import sign_receipt, verify_receipt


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
        return {
            "receipt_id": receipt["receipt_id"],
            "decision": receipt["decision"],
            "policy_version": receipt["policy_version"],
            "created_at": receipt["created_at"],
            "request_hash": receipt["request_hash"],
            "udt_trace_json": receipt["udt_trace_json"],
            "replay_status": receipt["replay_status"],
            "attestation_valid": receipt.get("attestation_valid"),
        }

    def save(self, receipt: Mapping[str, Any]) -> dict[str, Any]:
        data = dict(receipt)
        data["hmac_sig"] = sign_receipt(self.signed_fields(data), self.secret)
        data["receipt_json"] = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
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

    def get(self, receipt_id: str) -> Optional[dict[str, Any]]:
        with closing(self._connect()) as db:
            row = db.execute("SELECT * FROM receipts WHERE receipt_id = ?", (receipt_id,)).fetchone()
        if row is None:
            return None
        data = json.loads(row["receipt_json"])
        valid = verify_receipt(self.signed_fields(data), data.get("hmac_sig", ""), self.secret)
        data["integrity_valid"] = valid
        return data

    def health(self) -> bool:
        try:
            with closing(self._connect()) as db:
                db.execute("SELECT 1 FROM receipts LIMIT 1").fetchone()
                mode = db.execute("PRAGMA journal_mode").fetchone()[0]
            return str(mode).lower() == "wal"
        except sqlite3.Error:
            return False

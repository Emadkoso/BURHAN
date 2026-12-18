"""SQLite-backed append-only Covenant audit events and external checkpoints.

SQLite triggers block ordinary application UPDATE/DELETE operations. They are
not a security boundary against a database owner. HMAC checkpoints detect a
rewritten local history only when the signing key and checkpoint are kept
outside the database writer's control.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import sqlite3
from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, List, Mapping


_FIELDS = (
    "audit_sequence", "event_id", "previous_event_hash", "envelope_hash",
    "event_kind", "session_id", "adapter_id", "decision_id", "verdict_id",
    "kernel_version", "policy_profile_id", "event_hash",
)


def _canonical(value: Mapping[str, Any]) -> bytes:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def _checkpoint_payload(session_id: str, sequence: int, head_hash: str) -> bytes:
    return _canonical({
        "schema": "sentience.covenant.checkpoint.v1",
        "session_id": session_id,
        "audit_sequence": sequence,
        "head_hash": head_hash,
    })


class SQLiteAuditStore:
    """Persist audit events and verify hash chains against optional HMAC anchors.

    The caller supplies a secret key and must store the returned checkpoint in
    an independent system (for example, a separately administered service).
    Storing both key and checkpoint beside this SQLite file defeats the trust
    boundary. HMAC provides authenticity, not confidentiality or availability.
    """

    def __init__(self, path: str) -> None:
        if not isinstance(path, str) or not path.strip():
            raise ValueError("path must be a non-empty string")
        self.path = str(Path(path))
        self._connection = sqlite3.connect(self.path)
        self._connection.execute("PRAGMA journal_mode=WAL")
        self._connection.execute("PRAGMA synchronous=FULL")
        self._connection.execute(
            """CREATE TABLE IF NOT EXISTS covenant_audit_events (
                session_id TEXT NOT NULL,
                audit_sequence INTEGER NOT NULL,
                event_json TEXT NOT NULL,
                PRIMARY KEY (session_id, audit_sequence)
            )"""
        )
        self._connection.execute(
            """CREATE TRIGGER IF NOT EXISTS covenant_audit_no_update
            BEFORE UPDATE ON covenant_audit_events
            BEGIN SELECT RAISE(ABORT, 'audit events are append-only'); END"""
        )
        self._connection.execute(
            """CREATE TRIGGER IF NOT EXISTS covenant_audit_no_delete
            BEFORE DELETE ON covenant_audit_events
            BEGIN SELECT RAISE(ABORT, 'audit events are append-only'); END"""
        )
        self._connection.commit()

    def append(self, event: Any) -> None:
        record = asdict(event) if hasattr(event, "__dataclass_fields__") else dict(event)
        missing = set(_FIELDS) - set(record)
        if missing:
            raise ValueError("audit event missing fields: " + ", ".join(sorted(missing)))
        safe = {field: record[field] for field in _FIELDS}
        if not isinstance(safe["session_id"], str) or not safe["session_id"]:
            raise ValueError("session_id must be non-empty")
        encoded = _canonical(safe).decode("utf-8")
        with self._connection:
            previous = self._connection.execute(
                "SELECT audit_sequence FROM covenant_audit_events "
                "WHERE session_id=? ORDER BY audit_sequence DESC LIMIT 1",
                (safe["session_id"],),
            ).fetchone()
            expected_sequence = 1 if previous is None else int(previous[0]) + 1
            if safe["audit_sequence"] != expected_sequence:
                raise ValueError("audit sequence is not the next session sequence")
            self._connection.execute(
                "INSERT INTO covenant_audit_events(session_id, audit_sequence, event_json) "
                "VALUES (?, ?, ?)",
                (safe["session_id"], safe["audit_sequence"], encoded),
            )

    def events(self, session_id: str) -> List[Dict[str, Any]]:
        rows = self._connection.execute(
            "SELECT event_json FROM covenant_audit_events "
            "WHERE session_id=? ORDER BY audit_sequence",
            (session_id,),
        ).fetchall()
        return [json.loads(row[0]) for row in rows]

    def verify(self, session_id: str) -> bool:
        previous_hash = "0" * 64
        for expected_sequence, event in enumerate(self.events(session_id), start=1):
            if event.get("audit_sequence") != expected_sequence:
                return False
            if event.get("previous_event_hash") != previous_hash:
                return False
            try:
                body = {field: event[field] for field in _FIELDS if field != "event_hash"}
                expected_hash = hashlib.sha256(
                    bytes.fromhex(previous_hash) + _canonical(body)
                ).hexdigest()
            except (KeyError, TypeError, ValueError):
                return False
            if event.get("event_hash") != expected_hash:
                return False
            previous_hash = expected_hash
        return True

    def create_hmac_checkpoint(self, session_id: str, key: bytes) -> Dict[str, Any]:
        """Create an HMAC checkpoint; caller must anchor it outside this DB."""
        if not isinstance(key, bytes) or len(key) < 32:
            raise ValueError("checkpoint key must contain at least 32 bytes")
        if not self.verify(session_id):
            raise ValueError("cannot checkpoint an invalid audit chain")
        events = self.events(session_id)
        if not events:
            raise ValueError("cannot checkpoint an empty audit session")
        head = events[-1]
        payload = _checkpoint_payload(session_id, head["audit_sequence"], head["event_hash"])
        signature = hmac.new(key, payload, hashlib.sha256).hexdigest()
        return {
            "schema": "sentience.covenant.checkpoint.v1",
            "session_id": session_id,
            "audit_sequence": head["audit_sequence"],
            "head_hash": head["event_hash"],
            "hmac_sha256": signature,
        }

    def verify_hmac_checkpoint(
        self, session_id: str, checkpoint: Mapping[str, Any], key: bytes
    ) -> bool:
        """Verify chain and compare its head to an independently stored anchor."""
        if not isinstance(key, bytes) or len(key) < 32:
            raise ValueError("checkpoint key must contain at least 32 bytes")
        if not isinstance(checkpoint, Mapping):
            return False
        if checkpoint.get("schema") != "sentience.covenant.checkpoint.v1":
            return False
        if checkpoint.get("session_id") != session_id or not self.verify(session_id):
            return False
        events = self.events(session_id)
        sequence = checkpoint.get("audit_sequence")
        if isinstance(sequence, bool) or not isinstance(sequence, int) or sequence < 1:
            return False
        if len(events) < sequence:
            return False
        anchored_event = events[sequence - 1]
        if anchored_event.get("audit_sequence") != sequence:
            return False
        if not hmac.compare_digest(str(checkpoint.get("head_hash", "")), anchored_event["event_hash"]):
            return False
        payload = _checkpoint_payload(session_id, sequence, anchored_event["event_hash"])
        expected = hmac.new(key, payload, hashlib.sha256).hexdigest()
        return hmac.compare_digest(str(checkpoint.get("hmac_sha256", "")), expected)

    def close(self) -> None:
        self._connection.close()

    def __enter__(self) -> "SQLiteAuditStore":
        return self

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        self.close()

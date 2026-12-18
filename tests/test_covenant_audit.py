import hashlib
import json
import sqlite3
from dataclasses import dataclass

import pytest

from sentience.covenant_audit import SQLiteAuditStore


@dataclass
class Event:
    audit_sequence: int
    event_id: str
    previous_event_hash: str
    envelope_hash: str
    event_kind: str
    session_id: str
    adapter_id: str
    decision_id: str
    verdict_id: str
    kernel_version: str
    policy_profile_id: str
    event_hash: str


def _events(count=2):
    result = []
    previous = "0" * 64
    for sequence in range(1, count + 1):
        body = {
            "audit_sequence": sequence,
            "event_id": "event-%d" % sequence,
            "previous_event_hash": previous,
            "envelope_hash": "a" * 64,
            "event_kind": "OBSERVATION",
            "session_id": "session-a",
            "adapter_id": "adapter-a",
            "decision_id": None,
            "verdict_id": None,
            "kernel_version": "covenant-python/2",
            "policy_profile_id": "default",
        }
        encoded = json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
        digest = hashlib.sha256(bytes.fromhex(previous) + encoded).hexdigest()
        result.append(Event(event_hash=digest, **body))
        previous = digest
    return result


def test_sqlite_audit_persists_and_verifies_after_reopen(tmp_path):
    path = str(tmp_path / "audit.sqlite")
    for event in _events():
        with SQLiteAuditStore(path) as store:
            store.append(event)
    with SQLiteAuditStore(path) as reopened:
        assert len(reopened.events("session-a")) == 2
        assert reopened.verify("session-a")


def test_sqlite_audit_rejects_nonsequential_append(tmp_path):
    path = str(tmp_path / "audit.sqlite")
    with SQLiteAuditStore(path) as store:
        with pytest.raises(ValueError, match="next session sequence"):
            store.append(_events()[1])


def test_sqlite_audit_table_blocks_ordinary_update_and_delete(tmp_path):
    path = str(tmp_path / "audit.sqlite")
    with SQLiteAuditStore(path) as store:
        store.append(_events()[0])
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            store._connection.execute(
                "UPDATE covenant_audit_events SET event_json='{}' WHERE session_id='session-a'"
            )
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            store._connection.execute(
                "DELETE FROM covenant_audit_events WHERE session_id='session-a'"
            )
        assert store.verify("session-a")


def test_sqlite_audit_verifier_detects_database_tampering(tmp_path):
    path = str(tmp_path / "audit.sqlite")
    with SQLiteAuditStore(path) as store:
        store.append(_events()[0])
        store._connection.execute("DROP TRIGGER covenant_audit_no_update")
        store._connection.execute(
            "UPDATE covenant_audit_events SET event_json='{}' WHERE session_id='session-a'"
        )
        store._connection.commit()
        assert not store.verify("session-a")


def test_sqlite_audit_handles_10000_sequential_events(tmp_path):
    path = str(tmp_path / "audit.sqlite")
    events = _events(10000)
    with SQLiteAuditStore(path) as store:
        for event in events:
            store.append(event)
        assert len(store.events("session-a")) == 10000
        assert store.verify("session-a")

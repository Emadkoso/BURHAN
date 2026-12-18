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


def _recompute_hash_chain(events, start_index=0):
    """Re-hash a forged suffix, modeling an attacker who knows the format."""
    for index in range(start_index, len(events)):
        previous = "0" * 64 if index == 0 else events[index - 1]["event_hash"]
        events[index]["previous_event_hash"] = previous
        body = {key: value for key, value in events[index].items() if key != "event_hash"}
        events[index]["event_hash"] = hashlib.sha256(
            bytes.fromhex(previous)
            + json.dumps(body, ensure_ascii=False, sort_keys=True,
                         separators=(",", ":")).encode()
        ).hexdigest()


def test_hmac_checkpoint_detects_rewritten_event_and_rehashed_suffix(tmp_path):
    path = str(tmp_path / "anchored.sqlite")
    key = b"test-only-external-checkpoint-key-32bytes"
    with SQLiteAuditStore(path) as store:
        for event in _events(100):
            store.append(event)
        # In production, this checkpoint and key are held outside the DB writer.
        external_anchor = store.create_hmac_checkpoint("session-a", key)
        assert store.verify_hmac_checkpoint("session-a", external_anchor, key)

        store._connection.execute("DROP TRIGGER covenant_audit_no_update")
        rows = store.events("session-a")
        rows[49]["event_kind"] = "FORGED_EVENT"
        # The attacker recomputes the event 50 hash and every link through 100.
        _recompute_hash_chain(rows, start_index=49)
        for row in rows[49:]:
            store._connection.execute(
                "UPDATE covenant_audit_events SET event_json=? "
                "WHERE session_id=? AND audit_sequence=?",
                (json.dumps(row, sort_keys=True, separators=(",", ":")),
                 "session-a", row["audit_sequence"]),
            )
        store._connection.commit()

        # A locally self-consistent chain is not enough: the independent head
        # checkpoint still commits to the original sequence-100 hash.
        assert store.verify("session-a")
        assert not store.verify_hmac_checkpoint("session-a", external_anchor, key)


def test_hmac_checkpoint_rejects_wrong_key_and_modified_anchor(tmp_path):
    path = str(tmp_path / "anchor-key.sqlite")
    key = b"test-only-external-checkpoint-key-32bytes"
    with SQLiteAuditStore(path) as store:
        store.append(_events(1)[0])
        anchor = store.create_hmac_checkpoint("session-a", key)
        assert not store.verify_hmac_checkpoint(
            "session-a", anchor, b"wrong-key-material-which-is-32-bytes"
        )
        forged = dict(anchor)
        forged["head_hash"] = "f" * 64
        assert not store.verify_hmac_checkpoint("session-a", forged, key)


def test_hmac_checkpoint_remains_valid_after_later_appends(tmp_path):
    path = str(tmp_path / "periodic-anchor.sqlite")
    key = b"test-only-external-checkpoint-key-32bytes"
    with SQLiteAuditStore(path) as store:
        events = _events(2)
        store.append(events[0])
        anchor = store.create_hmac_checkpoint("session-a", key)
        store.append(events[1])
        assert store.verify("session-a")
        assert store.verify_hmac_checkpoint("session-a", anchor, key)

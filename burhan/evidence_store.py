"""Durable host-owned SQLite store and resolver for signed agent evidence.

The store persists signed HMAC evidence-registry records. It never accepts
trust anchors from workers, and it never treats a stored record as verified:
the native GATE verifier makes that decision at evaluation time.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Mapping, Optional, Sequence

from ebi_v01.spec import EpistemicTransition

from .evidence_bridge import EvidenceResolutionError


class EvidenceStoreError(RuntimeError):
    """Raised for missing, revoked, corrupt, or conflicting stored evidence."""


class SQLiteEvidenceStore:
    """Persistent evidence registry with immutable records and revocation tombstones.

    SQLite durability is local to this database. Record digests detect accidental
    corruption; they are not signatures or protection against a privileged actor
    rewriting both a record and its digest.
    """

    def __init__(self, path: str) -> None:
        if not isinstance(path, str) or not path.strip() or path == ":memory:":
            raise ValueError("a non-empty file-backed evidence store path is required")
        self.path = str(Path(path).expanduser().resolve())
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        try:
            with self._connect() as db:
                db.execute(
                    "CREATE TABLE IF NOT EXISTS evidence_records ("
                    "evidence_id TEXT PRIMARY KEY, record_json TEXT NOT NULL, "
                    "record_hash TEXT NOT NULL, created_at TEXT NOT NULL)"
                )
                db.execute(
                    "CREATE TABLE IF NOT EXISTS evidence_revocations ("
                    "evidence_id TEXT PRIMARY KEY, reason TEXT NOT NULL, "
                    "revoked_at TEXT NOT NULL, "
                    "FOREIGN KEY(evidence_id) REFERENCES evidence_records(evidence_id))"
                )
                db.execute(
                    "CREATE TABLE IF NOT EXISTS evidence_ingestion_events ("
                    "source_event_id TEXT PRIMARY KEY, evidence_id TEXT NOT NULL UNIQUE, "
                    "created_at TEXT NOT NULL, "
                    "FOREIGN KEY(evidence_id) REFERENCES evidence_records(evidence_id))"
                )
        except sqlite3.Error as exc:
            raise EvidenceStoreError("could not initialize SQLite evidence store") from exc

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path, timeout=30.0)
        db.execute("PRAGMA foreign_keys=ON")
        return db

    @staticmethod
    def _encode(record: Mapping[str, Any]) -> str:
        try:
            return json.dumps(dict(record), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        except (TypeError, ValueError) as exc:
            raise EvidenceStoreError("evidence record must be JSON serializable") from exc

    @staticmethod
    def _digest(encoded: str) -> str:
        return hashlib.sha256(encoded.encode("utf-8")).hexdigest()

    def register_signed_record(self, record: Mapping[str, Any]) -> Dict[str, Any]:
        """Insert one immutable signed record; duplicate IDs are never overwritten."""
        if not isinstance(record, Mapping):
            raise EvidenceStoreError("evidence record must be a mapping")
        required = ("evidence_id", "premise_id", "source_id", "evidence_span", "issuer_key_id", "signature")
        if any(not isinstance(record.get(key), str) or not record[key].strip() for key in required):
            raise EvidenceStoreError("signed evidence record is missing required identity or signature fields")
        if record.get("verified") is not True:
            raise EvidenceStoreError("only issuer-attested verified records can enter this registry")
        encoded = self._encode(record)
        digest = self._digest(encoded)
        now = datetime.now(timezone.utc).isoformat()
        with self._lock:
            try:
                with self._connect() as db:
                    db.execute("BEGIN IMMEDIATE")
                    db.execute(
                        "INSERT INTO evidence_records(evidence_id, record_json, record_hash, created_at) "
                        "VALUES(?, ?, ?, ?)",
                        (record["evidence_id"], encoded, digest, now),
                    )
                    source_event_id = record.get("source_event_id")
                    if source_event_id is not None:
                        if not isinstance(source_event_id, str) or not source_event_id.strip():
                            raise EvidenceStoreError("source_event_id must be a non-empty string")
                        db.execute(
                            "INSERT INTO evidence_ingestion_events(source_event_id, evidence_id, created_at) "
                            "VALUES(?, ?, ?)",
                            (source_event_id, record["evidence_id"], now),
                        )
                    db.commit()
            except sqlite3.IntegrityError as exc:
                raise EvidenceStoreError(
                    "evidence_id or source_event_id already exists; evidence records are immutable and ingestion is replay-protected"
                ) from exc
            except sqlite3.Error as exc:
                raise EvidenceStoreError("could not persist evidence record") from exc
        return {"evidence_id": record["evidence_id"], "record_hash": digest, "created_at": now}

    def revoke(self, evidence_id: str, reason: str) -> Dict[str, Any]:
        """Append a permanent revocation tombstone; records cannot be reactivated."""
        if not isinstance(evidence_id, str) or not evidence_id.strip():
            raise EvidenceStoreError("evidence_id is required")
        if not isinstance(reason, str) or not reason.strip():
            raise EvidenceStoreError("revocation reason is required")
        now = datetime.now(timezone.utc).isoformat()
        with self._lock:
            try:
                with self._connect() as db:
                    db.execute("BEGIN IMMEDIATE")
                    exists = db.execute(
                        "SELECT 1 FROM evidence_records WHERE evidence_id=?", (evidence_id,)
                    ).fetchone()
                    if exists is None:
                        raise EvidenceStoreError("cannot revoke an unknown evidence_id")
                    db.execute(
                        "INSERT INTO evidence_revocations(evidence_id, reason, revoked_at) VALUES(?, ?, ?)",
                        (evidence_id, reason, now),
                    )
                    db.commit()
            except sqlite3.IntegrityError as exc:
                raise EvidenceStoreError("evidence_id is already revoked") from exc
            except sqlite3.Error as exc:
                raise EvidenceStoreError("could not persist evidence revocation") from exc
        return {"evidence_id": evidence_id, "revoked": True, "revoked_at": now}

    def get_many(self, evidence_ids: Sequence[str]) -> tuple:
        """Load records in caller order and reject missing, revoked, or corrupted entries."""
        if not isinstance(evidence_ids, (list, tuple)) or not evidence_ids:
            raise EvidenceStoreError("at least one evidence ID is required")
        if any(not isinstance(item, str) or not item.strip() for item in evidence_ids):
            raise EvidenceStoreError("evidence IDs must be non-empty strings")
        if len(set(evidence_ids)) != len(evidence_ids):
            raise EvidenceStoreError("duplicate evidence IDs are not permitted")
        placeholders = ",".join("?" for _ in evidence_ids)
        with self._lock:
            try:
                with self._connect() as db:
                    db.execute("BEGIN")
                    rows = db.execute(
                        "SELECT evidence_id, record_json, record_hash FROM evidence_records "
                        "WHERE evidence_id IN (" + placeholders + ")",
                        tuple(evidence_ids),
                    ).fetchall()
                    revoked = {
                        row[0] for row in db.execute(
                            "SELECT evidence_id FROM evidence_revocations WHERE evidence_id IN ("
                            + placeholders + ")", tuple(evidence_ids),
                        ).fetchall()
                    }
            except sqlite3.Error as exc:
                raise EvidenceStoreError("could not read evidence registry") from exc
        by_id = {row[0]: row for row in rows}
        missing = [item for item in evidence_ids if item not in by_id]
        if missing:
            raise EvidenceStoreError("unknown evidence IDs: " + ", ".join(missing))
        if revoked:
            raise EvidenceStoreError("revoked evidence IDs: " + ", ".join(sorted(revoked)))
        records = []
        for evidence_id in evidence_ids:
            _, encoded, stored_hash = by_id[evidence_id]
            if self._digest(encoded) != stored_hash:
                raise EvidenceStoreError("stored evidence digest mismatch: " + evidence_id)
            try:
                record = json.loads(encoded)
            except (TypeError, ValueError) as exc:
                raise EvidenceStoreError("stored evidence JSON is invalid: " + evidence_id) from exc
            if not isinstance(record, dict) or record.get("evidence_id") != evidence_id:
                raise EvidenceStoreError("stored evidence identity mismatch: " + evidence_id)
            records.append(deepcopy(record))
        return tuple(records)

    def audit(self) -> Dict[str, Any]:
        """Verify all record digests and revocation references."""
        with self._lock:
            try:
                with self._connect() as db:
                    db.execute("BEGIN")
                    records = db.execute(
                        "SELECT evidence_id, record_json, record_hash FROM evidence_records ORDER BY evidence_id"
                    ).fetchall()
                    revocations = db.execute(
                        "SELECT evidence_id, reason, revoked_at FROM evidence_revocations ORDER BY evidence_id"
                    ).fetchall()
            except sqlite3.Error as exc:
                raise EvidenceStoreError("could not audit evidence registry") from exc
        invalid = []
        expected_events = {}
        for evidence_id, encoded, digest in records:
            if self._digest(encoded) != digest:
                invalid.append(evidence_id)
                continue
            try:
                decoded = json.loads(encoded)
            except (TypeError, ValueError):
                invalid.append(evidence_id)
                continue
            source_event_id = decoded.get("source_event_id") if isinstance(decoded, dict) else None
            if source_event_id is not None:
                expected_events[source_event_id] = evidence_id
        record_ids = {row[0] for row in records}
        orphaned = [row[0] for row in revocations if row[0] not in record_ids]
        try:
            with self._connect() as db:
                event_rows = db.execute(
                    "SELECT source_event_id, evidence_id FROM evidence_ingestion_events ORDER BY source_event_id"
                ).fetchall()
        except sqlite3.Error as exc:
            raise EvidenceStoreError("could not audit ingestion replay index") from exc
        actual_events = {row[0]: row[1] for row in event_rows}
        replay_index_mismatches = sorted(
            event_id for event_id in set(expected_events) | set(actual_events)
            if expected_events.get(event_id) != actual_events.get(event_id)
        )
        return {
            "integrity_valid": not invalid and not orphaned and not replay_index_mismatches,
            "record_count": len(records),
            "revoked_count": len(revocations),
            "ingestion_event_count": len(event_rows),
            "invalid_record_ids": invalid,
            "orphaned_revocations": orphaned,
            "replay_index_mismatches": replay_index_mismatches,
            "persistent": True,
            "independent_checkpoint": False,
        }


class SQLiteEvidenceResolver:
    """Resolve worker refs only through a host-owned persistent registry.

    Factories are host code, not worker callbacks. They translate retrieved
    records into BURHAN-native Warrant and EBI structures. The resolver replaces
    any factory-supplied registry with the exact stored records and validates
    all premise and EBI evidence references before the engines are invoked.
    """

    def __init__(
        self,
        *,
        store: SQLiteEvidenceStore,
        warrant_request_factory: Callable[[Sequence[Mapping[str, Any]], Mapping[str, Any], Mapping[str, Any]], Mapping[str, Any]],
        ebi_transition_factory: Callable[[Sequence[Mapping[str, Any]], Mapping[str, Any], Mapping[str, Any]], EpistemicTransition],
        require_expiry: bool = True,
    ) -> None:
        if not isinstance(store, SQLiteEvidenceStore):
            raise TypeError("store must be a host-owned SQLiteEvidenceStore")
        if not callable(warrant_request_factory) or not callable(ebi_transition_factory):
            raise TypeError("native Warrant and EBI factories must be trusted host callables")
        self.store = store
        self._warrant_factory = warrant_request_factory
        self._ebi_factory = ebi_transition_factory
        self.require_expiry = bool(require_expiry)

    @staticmethod
    def _field(value: Any, name: str, default: Any = None) -> Any:
        return value.get(name, default) if isinstance(value, Mapping) else getattr(value, name, default)

    def __call__(
        self,
        evidence_refs: Sequence[str],
        task: Mapping[str, Any],
        worker_output: Mapping[str, Any],
    ) -> Dict[str, Any]:
        try:
            records = self.store.get_many(tuple(evidence_refs))
        except EvidenceStoreError as exc:
            raise EvidenceResolutionError(str(exc)) from exc

        try:
            warrant_request = self._warrant_factory(records, deepcopy(dict(task)), deepcopy(dict(worker_output)))
            ebi_transition = self._ebi_factory(records, deepcopy(dict(task)), deepcopy(dict(worker_output)))
        except Exception as exc:
            raise EvidenceResolutionError("host native-input factory failed") from exc
        if not isinstance(warrant_request, Mapping):
            raise EvidenceResolutionError("host Warrant factory must return a mapping")
        if not isinstance(ebi_transition, EpistemicTransition):
            raise EvidenceResolutionError("host EBI factory must return an EpistemicTransition")

        request = deepcopy(dict(warrant_request))
        premises = request.get("premises")
        decision = request.get("decision")
        if not isinstance(premises, list) or not isinstance(decision, Mapping):
            raise EvidenceResolutionError("host Warrant request requires premises and decision")
        if len(premises) != len(records):
            raise EvidenceResolutionError("Warrant premises must map one-to-one to stored evidence records")

        by_premise = {record["premise_id"]: record for record in records}
        if len(by_premise) != len(records):
            raise EvidenceResolutionError("stored evidence records contain duplicate premise IDs")
        seen_premises = set()
        for premise in premises:
            if not isinstance(premise, Mapping):
                raise EvidenceResolutionError("Warrant premises must be mappings")
            premise_id = premise.get("premise_id")
            record = by_premise.get(premise_id)
            if record is None or premise_id in seen_premises:
                raise EvidenceResolutionError("Warrant premise does not uniquely match stored evidence")
            seen_premises.add(premise_id)
            if (
                premise.get("verified") is not True
                or premise.get("source_id") != record.get("source_id")
                or premise.get("evidence_span") != record.get("evidence_span")
            ):
                raise EvidenceResolutionError("Warrant premise identity or span differs from stored evidence")
        if seen_premises != set(by_premise):
            raise EvidenceResolutionError("Warrant premises omit stored evidence")

        decision = dict(decision)
        if self.require_expiry:
            missing_expiry = [
                record["evidence_id"] for record in records
                if not isinstance(record.get("expires_at"), str) or not record["expires_at"].strip()
            ]
            if missing_expiry:
                raise EvidenceResolutionError(
                    "stored evidence requires signed expires_at metadata: " + ", ".join(missing_expiry)
                )
            decision["as_of"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        request["decision"] = decision
        # Never trust a factory-provided or worker-provided evidence registry.
        request["evidence_registry"] = [deepcopy(dict(record)) for record in records]

        transition_refs = set()
        input_claims = self._field(ebi_transition, "input_claims", ())
        if not isinstance(input_claims, (list, tuple)) or not input_claims:
            raise EvidenceResolutionError("EBI transition must contain input claims")
        for claim in list(input_claims) + [self._field(ebi_transition, "output_claim")]:
            if claim is None:
                raise EvidenceResolutionError("EBI transition output claim is missing")
            refs = self._field(claim, "evidence_refs", ())
            if not isinstance(refs, (list, tuple)):
                raise EvidenceResolutionError("EBI claim evidence_refs must be a sequence")
            transition_refs.update(refs)
        if transition_refs != set(evidence_refs):
            raise EvidenceResolutionError("EBI claim evidence_refs must exactly match stored worker references")

        return {"warrant_request": request, "ebi_transition": ebi_transition}

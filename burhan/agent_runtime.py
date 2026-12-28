"""Host-controlled execution runtime for governed BURHAN agent work.

The runtime invokes explicitly injected worker callables. It does not create
LLM sessions, grant tool permissions, approve reviews, or merge repository code.
Governance roster and task state are atomically snapshotted to SQLite alongside
the durable append-only audit journal.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional

from .evidence_bridge import EvidenceResolutionError
from .multi_agent_governance import GovernanceError, MultiAgentGovernance


class RuntimeErrorBase(RuntimeError):
    """Base error raised by the governed runtime."""


class RuntimeConfigurationError(RuntimeErrorBase):
    """Raised for invalid worker or runtime configuration."""


class RuntimeJournalError(RuntimeErrorBase):
    """Raised when the persistent audit journal cannot be verified or written."""



class RuntimeGovernanceStoreError(RuntimeErrorBase):
    """Raised when persistent governance state is corrupt or cannot be committed."""


class SQLiteGovernanceStore:
    """Atomic SQLite snapshots for the governance roster, tasks and event chain."""

    def __init__(self, path: str) -> None:
        self.path = str(Path(path).expanduser().resolve())
        self._lock = threading.RLock()
        try:
            with sqlite3.connect(self.path, timeout=30.0) as db:
                db.execute(
                    "CREATE TABLE IF NOT EXISTS governance_state ("
                    "singleton INTEGER PRIMARY KEY CHECK(singleton = 1), "
                    "snapshot_json TEXT NOT NULL, snapshot_hash TEXT NOT NULL)"
                )
        except sqlite3.Error as exc:
            raise RuntimeGovernanceStoreError("could not initialize governance state store") from exc

    @staticmethod
    def _encode(state: Mapping[str, Any]) -> str:
        try:
            return json.dumps(dict(state), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        except (TypeError, ValueError) as exc:
            raise RuntimeGovernanceStoreError("governance state must be JSON serializable") from exc

    def load(self) -> Optional[Dict[str, Any]]:
        with self._lock:
            try:
                with sqlite3.connect(self.path, timeout=30.0) as db:
                    row = db.execute(
                        "SELECT snapshot_json, snapshot_hash FROM governance_state WHERE singleton=1"
                    ).fetchone()
            except sqlite3.Error as exc:
                raise RuntimeGovernanceStoreError("could not read governance state") from exc
        if row is None:
            return None
        encoded, stored_hash = row
        actual_hash = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
        if actual_hash != stored_hash:
            raise RuntimeGovernanceStoreError("governance state snapshot hash mismatch")
        try:
            state = json.loads(encoded)
        except (TypeError, ValueError) as exc:
            raise RuntimeGovernanceStoreError("governance state snapshot is invalid JSON") from exc
        if not isinstance(state, dict):
            raise RuntimeGovernanceStoreError("governance state snapshot must be an object")
        return state

    def save(self, state: Mapping[str, Any]) -> str:
        encoded = self._encode(state)
        digest = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
        with self._lock:
            try:
                with sqlite3.connect(self.path, timeout=30.0) as db:
                    db.execute("BEGIN IMMEDIATE")
                    db.execute(
                        "INSERT INTO governance_state(singleton, snapshot_json, snapshot_hash) "
                        "VALUES(1, ?, ?) ON CONFLICT(singleton) DO UPDATE SET "
                        "snapshot_json=excluded.snapshot_json, snapshot_hash=excluded.snapshot_hash",
                        (encoded, digest),
                    )
                    db.commit()
            except sqlite3.Error as exc:
                raise RuntimeGovernanceStoreError("could not commit governance state") from exc
        return digest


class SQLiteAuditJournal:
    """Append-only, hash-chained SQLite audit journal.

    SQLite transactions serialize concurrent writers. The chain is tamper
    evident, not tamper proof: a privileged attacker able to rewrite the whole
    database can recompute it. Deployments should export checkpoints elsewhere.
    """

    ZERO_HASH = "0" * 64

    def __init__(self, path: str) -> None:
        if not isinstance(path, str) or not path.strip():
            raise RuntimeJournalError("journal path must be a non-empty string")
        if path == ":memory:":
            raise RuntimeJournalError("a file-backed journal path is required for durable auditing")
        self.path = str(Path(path).expanduser().resolve())
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        try:
            with self._connect() as db:
                db.execute(
                    "CREATE TABLE IF NOT EXISTS runtime_events ("
                    "sequence INTEGER PRIMARY KEY, event_type TEXT NOT NULL, "
                    "payload_json TEXT NOT NULL, previous_hash TEXT NOT NULL, "
                    "event_hash TEXT NOT NULL UNIQUE)"
                )
                db.execute(
                    "CREATE TABLE IF NOT EXISTS runtime_metadata ("
                    "key TEXT PRIMARY KEY, value TEXT NOT NULL)"
                )
                db.execute(
                    "INSERT OR IGNORE INTO runtime_metadata(key, value) VALUES('head_hash', ?)",
                    (self.ZERO_HASH,),
                )
        except sqlite3.Error as exc:
            raise RuntimeJournalError("could not initialize SQLite audit journal") from exc
        self.verify()

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path, timeout=30.0)
        db.row_factory = sqlite3.Row
        return db

    @staticmethod
    def _digest(sequence: int, event_type: str, payload_json: str, previous_hash: str) -> str:
        body = {
            "sequence": sequence,
            "event_type": event_type,
            "payload_json": payload_json,
            "previous_hash": previous_hash,
        }
        encoded = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        return hashlib.sha256(encoded.encode("utf-8")).hexdigest()

    def append(self, event_type: str, payload: Mapping[str, Any]) -> Dict[str, Any]:
        if not isinstance(event_type, str) or not event_type.strip():
            raise RuntimeJournalError("event_type is required")
        try:
            payload_json = json.dumps(
                dict(payload), sort_keys=True, separators=(",", ":"), ensure_ascii=False
            )
        except (TypeError, ValueError) as exc:
            raise RuntimeJournalError("event payload must be JSON serializable") from exc
        with self._lock:
            try:
                with self._connect() as db:
                    db.execute("BEGIN IMMEDIATE")
                    row = db.execute(
                        "SELECT sequence, event_hash FROM runtime_events "
                        "ORDER BY sequence DESC LIMIT 1"
                    ).fetchone()
                    sequence = (int(row["sequence"]) + 1) if row else 1
                    previous_hash = row["event_hash"] if row else self.ZERO_HASH
                    digest = self._digest(sequence, event_type, payload_json, previous_hash)
                    db.execute(
                        "INSERT INTO runtime_events"
                        "(sequence, event_type, payload_json, previous_hash, event_hash) "
                        "VALUES(?, ?, ?, ?, ?)",
                        (sequence, event_type, payload_json, previous_hash, digest),
                    )
                    db.execute(
                        "UPDATE runtime_metadata SET value=? WHERE key='head_hash'",
                        (digest,),
                    )
                    db.commit()
            except sqlite3.Error as exc:
                raise RuntimeJournalError("could not append audit event") from exc
        return {
            "sequence": sequence,
            "event_type": event_type,
            "payload": json.loads(payload_json),
            "previous_hash": previous_hash,
            "event_hash": digest,
        }

    def verify(self) -> Dict[str, Any]:
        with self._lock:
            try:
                with self._connect() as db:
                    rows = db.execute(
                        "SELECT sequence, event_type, payload_json, previous_hash, event_hash "
                        "FROM runtime_events ORDER BY sequence"
                    ).fetchall()
                    head_row = db.execute(
                        "SELECT value FROM runtime_metadata WHERE key='head_hash'"
                    ).fetchone()
            except sqlite3.Error as exc:
                raise RuntimeJournalError("could not read audit journal") from exc
        previous = self.ZERO_HASH
        valid = True
        for expected, row in enumerate(rows, 1):
            digest = self._digest(
                int(row["sequence"]), row["event_type"],
                row["payload_json"], row["previous_hash"],
            )
            if (
                int(row["sequence"]) != expected
                or row["previous_hash"] != previous
                or row["event_hash"] != digest
            ):
                valid = False
                break
            previous = row["event_hash"]
        stored_head = head_row["value"] if head_row else None
        valid = valid and stored_head == previous
        return {
            "event_count": len(rows),
            "integrity_valid": valid,
            "head_hash": stored_head,
            "persistent": True,
            "independent_checkpoint": False,
            "mode": "sqlite_hash_chain",
        }

    def events(self) -> List[Dict[str, Any]]:
        with self._lock:
            with self._connect() as db:
                rows = db.execute(
                    "SELECT sequence, event_type, payload_json, previous_hash, event_hash "
                    "FROM runtime_events ORDER BY sequence"
                ).fetchall()
        return [
            {
                "sequence": int(row["sequence"]),
                "event_type": row["event_type"],
                "payload": json.loads(row["payload_json"]),
                "previous_hash": row["previous_hash"],
                "event_hash": row["event_hash"],
            }
            for row in rows
        ]


class AgentRuntime:
    """Execute governed tasks through explicitly registered role workers.

    A worker is a trusted host-injected callable accepting a task dictionary
    and returning summary/evidence_refs/changed_paths/test_status. Workers do
    not receive a GitHub client or merge authority through this interface.
    """

    def __init__(
        self,
        workers: Mapping[str, Callable[[Dict[str, Any]], Mapping[str, Any]]],
        journal_path: str,
        governance: Optional[MultiAgentGovernance] = None,
        max_workers: int = 10,
        evidence_bridge: Optional[Any] = None,
    ) -> None:
        if not isinstance(workers, Mapping) or not workers:
            raise RuntimeConfigurationError("at least one role worker must be registered")
        if isinstance(max_workers, bool) or not isinstance(max_workers, int) or not 1 <= max_workers <= 100:
            raise RuntimeConfigurationError("max_workers must be between 1 and 100")
        normalized: Dict[str, Callable[[Dict[str, Any]], Mapping[str, Any]]] = {}
        for role, worker in workers.items():
            if not isinstance(role, str) or not role.strip() or not callable(worker):
                raise RuntimeConfigurationError("workers must map non-empty role names to callables")
            normalized[role.strip()] = worker
        self.journal = SQLiteAuditJournal(journal_path)
        self.governance_store = SQLiteGovernanceStore(self.journal.path)
        seed_governance = governance or MultiAgentGovernance(agent_count=10)
        persisted_state = self.governance_store.load()
        if persisted_state is None:
            self.governance = seed_governance
            self.governance_store.save(self.governance.export_state())
        else:
            self.governance = MultiAgentGovernance.from_state(
                persisted_state, host_authorizer=getattr(seed_governance, "_host_authorizer", None)
            )
        self.max_workers = max_workers
        if evidence_bridge is not None and not callable(getattr(evidence_bridge, "verify_result", None)):
            raise RuntimeConfigurationError("evidence_bridge must provide verify_result()")
        self.evidence_bridge = evidence_bridge
        self._workers = normalized
        self._governance_lock = threading.RLock()
        self.journal.append("runtime_initialized", {
            "registered_worker_roles": sorted(self._workers),
            "roster_size": self.governance.roster()["agent_count"],
            "max_workers": self.max_workers,
        })


    def _persist_governance(self) -> None:
        """Commit a snapshot or roll memory back to the last durable state."""
        try:
            self.governance_store.save(self.governance.export_state())
        except Exception:
            previous = self.governance_store.load()
            if previous is not None:
                self.governance = MultiAgentGovernance.from_state(
                    previous, host_authorizer=getattr(self.governance, "_host_authorizer", None)
                )
            raise


    def scale_roster(self, target_count: int) -> Dict[str, Any]:
        """Scale agent identities through the durable host-controlled runtime facade."""
        with self._governance_lock:
            roster = self.governance.scale_roster(target_count)
            self._persist_governance()
        self.journal.append("roster_scaled", {"agent_count": roster["agent_count"]})
        return roster

    def create_task(
        self,
        task_id: str,
        title: str,
        required_capabilities: Iterable[str],
        risk: str = "medium",
        description: str = "",
    ) -> Dict[str, Any]:
        with self._governance_lock:
            task = self.governance.create_task(
                task_id, title, list(required_capabilities), risk=risk, description=description
            )
            self._persist_governance()
        self.journal.append("task_created", {
            "task_id": task_id, "risk": risk,
            "required_capabilities": task["required_capabilities"],
        })
        return task

    def run_task(self, task_id: str) -> Dict[str, Any]:
        """Assign and execute one task; worker failures are journaled and re-raised."""
        with self._governance_lock:
            task = self.governance.assign_task(task_id)
            agent = self.governance.agents[task["assigned_agent"]]
            self._persist_governance()
        role = agent["role"]
        worker = self._workers.get(role)
        if worker is None:
            self.journal.append("worker_unavailable", {
                "task_id": task_id, "agent_id": agent["agent_id"], "role": role,
            })
            with self._governance_lock:
                self.governance.release_failed_assignment(
                    task_id, agent["agent_id"], "no worker registered for role " + role
                )
                self._persist_governance()
            raise RuntimeConfigurationError("no worker registered for assigned role: " + role)
        self.journal.append("worker_started", {
            "task_id": task_id, "agent_id": agent["agent_id"], "role": role,
        })
        try:
            output = worker(dict(task))
            if not isinstance(output, Mapping):
                raise RuntimeConfigurationError("worker output must be a mapping")
            required = ("summary", "evidence_refs")
            if any(key not in output for key in required):
                raise RuntimeConfigurationError("worker output requires summary and evidence_refs")
            summary = output["summary"]
            evidence_refs = output["evidence_refs"]
            changed_paths = output.get("changed_paths", [])
            test_status = output.get("test_status", "not_run")
            evidence_verification = None
            if self.evidence_bridge is not None:
                try:
                    evidence_verification = self.evidence_bridge.verify_result(
                        task=task,
                        worker_output=dict(output),
                        decision_id=task_id,
                    )
                except EvidenceResolutionError as exc:
                    self.journal.append("worker_evidence_resolution_failed", {
                        "task_id": task_id,
                        "agent_id": agent["agent_id"],
                        "evidence_refs": list(evidence_refs) if isinstance(evidence_refs, (list, tuple)) else [],
                        "error_type": type(exc).__name__,
                        "error": str(exc)[:300],
                    })
                    raise RuntimeConfigurationError(
                        "worker evidence could not be resolved from the trusted registry"
                    ) from exc
                except Exception as exc:
                    self.journal.append("worker_evidence_bridge_failed", {
                        "task_id": task_id,
                        "agent_id": agent["agent_id"],
                        "error_type": type(exc).__name__,
                        "error": str(exc)[:300],
                    })
                    raise RuntimeConfigurationError(
                        "native evidence verification bridge failed unexpectedly"
                    ) from exc
                if not isinstance(evidence_verification, Mapping):
                    raise RuntimeConfigurationError("evidence bridge returned an invalid report")
                if evidence_verification.get("verified") is not True:
                    self.journal.append("worker_evidence_rejected", {
                        "task_id": task_id,
                        "agent_id": agent["agent_id"],
                        "evidence_refs": list(evidence_verification.get("evidence_refs", [])),
                        "gate_outcome": evidence_verification.get("gate_outcome"),
                        "replay_status": evidence_verification.get("replay_status"),
                        "reasons": list(evidence_verification.get("reasons", []))[:30],
                        "chain_head_hash": evidence_verification.get("chain_head_hash"),
                    })
                    raise RuntimeConfigurationError(
                        "worker evidence did not pass native BURHAN verification"
                    )
            with self._governance_lock:
                submitted = self.governance.submit_result(
                    task_id, agent["agent_id"], summary, evidence_refs,
                    changed_paths, test_status,
                    evidence_verification=evidence_verification,
                )
                self._persist_governance()
            self.journal.append("worker_result_submitted", {
                "task_id": task_id, "agent_id": agent["agent_id"],
                "status": submitted["status"],
                "evidence_refs": submitted["result"]["evidence_refs"],
                "changed_paths": submitted["result"]["changed_paths"],
                "test_status": submitted["result"]["test_status"],
                "evidence_verified": bool(
                    (submitted["result"].get("evidence_verification") or {}).get("verified")
                ),
                "evidence_replay_status": (
                    (submitted["result"].get("evidence_verification") or {}).get("replay_status")
                ),
            })
            return submitted
        except Exception as exc:
            with self._governance_lock:
                current = self.governance.tasks.get(task_id, {})
                if current.get("status") == "assigned" and current.get("assigned_agent") == agent["agent_id"]:
                    self.governance.release_failed_assignment(
                        task_id, agent["agent_id"],
                        "%s: %s" % (type(exc).__name__, str(exc)),
                    )
                    self._persist_governance()
            self.journal.append("worker_failed", {
                "task_id": task_id, "agent_id": agent["agent_id"],
                "error_type": type(exc).__name__,
                "error": str(exc)[:500],
                "requeued": True,
            })
            raise

    def run_many(self, task_ids: Iterable[str]) -> List[Dict[str, Any]]:
        """Run independent tasks concurrently with a hard host-side worker bound."""
        ids = list(task_ids)
        if len(ids) != len(set(ids)):
            raise RuntimeConfigurationError("task_ids must be unique")
        if not ids:
            return []
        results: Dict[str, Dict[str, Any]] = {}
        failures: Dict[str, str] = {}
        with ThreadPoolExecutor(max_workers=min(self.max_workers, len(ids))) as pool:
            futures = {pool.submit(self.run_task, task_id): task_id for task_id in ids}
            for future in as_completed(futures):
                task_id = futures[future]
                try:
                    results[task_id] = future.result()
                except Exception as exc:
                    failures[task_id] = "%s: %s" % (type(exc).__name__, str(exc))
        ordered = [{"task_id": task_id, "result": results[task_id]} for task_id in ids if task_id in results]
        if failures:
            self.journal.append("batch_completed_with_failures", {
                "failed_task_ids": sorted(failures),
                "failure_types": {key: value.split(":", 1)[0] for key, value in failures.items()},
            })
            raise BatchExecutionError(ordered, failures)
        self.journal.append("batch_completed", {"task_ids": ids, "completed": len(ordered)})
        return ordered

    def review_task(
        self, task_id: str, reviewer_id: str, verdict: str, reasons: Iterable[str]
    ) -> Dict[str, Any]:
        with self._governance_lock:
            reviewed = self.governance.review_result(task_id, reviewer_id, verdict, list(reasons))
            self._persist_governance()
        self.journal.append("review_recorded", {
            "task_id": task_id, "reviewer_id": reviewer_id,
            "verdict": verdict, "status": reviewed["status"],
        })
        return reviewed

    def audit(self) -> Dict[str, Any]:
        result = self.journal.verify()
        result["governance_state_persistent"] = True
        result["governance_state_hash"] = hashlib.sha256(
            self.governance_store._encode(self.governance.export_state()).encode("utf-8")
        ).hexdigest()
        return result


class BatchExecutionError(RuntimeErrorBase):
    """Batch failure carrying successful results and per-task failure summaries."""

    def __init__(self, completed: List[Dict[str, Any]], failures: Dict[str, str]) -> None:
        self.completed = completed
        self.failures = dict(failures)
        super().__init__(
            "one or more governed tasks failed: " + ", ".join(sorted(failures))
        )

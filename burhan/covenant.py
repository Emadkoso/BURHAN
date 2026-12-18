"""Covenant v2: transport-neutral witness, evidence checks and audit chain.

This first implementation is record/verification only. It does not dispatch
actions and does not replace NPC, Agent or embodied runtimes.
"""
from __future__ import annotations

import hashlib
import json
import math
import uuid
from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

ABI_VERSION = 2
SOURCE_KINDS = frozenset({"SENSOR", "MODEL", "TOOL", "MEMORY", "HUMAN", "SIMULATOR"})
INTEGRITY_STATES = frozenset({"UNKNOWN", "VERIFIED", "FAILED"})
VERDICT_STATES = frozenset({"ALLOW", "REJECT", "REVISE", "INDETERMINATE"})
MAX_PROVENANCE_DEPTH = 10


def _nonempty(value: str, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("%s must be a non-empty string" % name)
    return value.strip()


def _json_value(value: Any, *, max_bytes: int, name: str) -> Any:
    try:
        encoded = json.dumps(
            value, ensure_ascii=False, allow_nan=False, sort_keys=True,
            separators=(",", ":"),
        )
        if len(encoded.encode("utf-8")) > max_bytes:
            raise ValueError("%s exceeds max_payload_bytes" % name)
        return json.loads(encoded)
    except (TypeError, OverflowError) as exc:
        raise ValueError("%s must be finite JSON-compatible data" % name) from exc


def _confidence(value: Optional[float], name: str) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError("%s must be a number or None" % name)
    result = float(value)
    if not math.isfinite(result) or not 0.0 <= result <= 1.0:
        raise ValueError("%s must be finite and in [0, 1]" % name)
    return result


@dataclass(frozen=True)
class CovenantVerdict:
    verdict_id: str
    decision_id: str
    status: str
    checks: Tuple[Mapping[str, Any], ...]
    required_adapter_response: str
    policy_profile_id: str
    kernel_version: str = "covenant-python/2"


@dataclass(frozen=True)
class CovenantAuditEvent:
    audit_sequence: int
    event_id: str
    previous_event_hash: str
    envelope_hash: str
    event_kind: str
    session_id: str
    adapter_id: str
    decision_id: Optional[str]
    verdict_id: Optional[str]
    kernel_version: str
    policy_profile_id: str
    event_hash: str


class CovenantKernel:
    """Bounded record-only Covenant implementation.

    ALLOW is an assessment of configured generic checks, never an execution
    authorization. A host-owned gateway is required before any dispatch.
    """

    def __init__(
        self,
        adapter_id: str,
        domain: str,
        *,
        session_id: Optional[str] = None,
        policy_profile_id: str = "default",
        max_payload_bytes: int = 65536,
        audit_store: Optional[Any] = None,
    ) -> None:
        self.adapter_id = _nonempty(adapter_id, "adapter_id")
        self.domain = _nonempty(domain, "domain")
        self.session_id = _nonempty(session_id or uuid.uuid4().hex, "session_id")
        self.policy_profile_id = _nonempty(policy_profile_id, "policy_profile_id")
        if isinstance(max_payload_bytes, bool) or not isinstance(max_payload_bytes, int):
            raise TypeError("max_payload_bytes must be an integer")
        if max_payload_bytes < 256:
            raise ValueError("max_payload_bytes must be at least 256")
        self.max_payload_bytes = max_payload_bytes
        if audit_store is not None and not callable(getattr(audit_store, "append", None)):
            raise TypeError("audit_store must provide append(event)")
        self._audit_store = audit_store
        self._sequence = 0
        self._last_monotonic_time_ns = -1
        self._observations: Dict[str, Dict[str, Any]] = {}
        self._proposals: Dict[str, Dict[str, Any]] = {}
        self._verdicts: Dict[str, CovenantVerdict] = {}
        self._audit: List[CovenantAuditEvent] = []

    def _record(
        self, kind: str, payload: Mapping[str, Any], monotonic_time_ns: int,
        *, decision_id: Optional[str] = None, verdict_id: Optional[str] = None,
    ) -> CovenantAuditEvent:
        if isinstance(monotonic_time_ns, bool) or not isinstance(monotonic_time_ns, int):
            raise TypeError("monotonic_time_ns must be an integer")
        if monotonic_time_ns < 0:
            raise ValueError("monotonic_time_ns must be non-negative")
        if monotonic_time_ns < self._last_monotonic_time_ns:
            raise ValueError("monotonic_time_ns must not move backwards")
        next_sequence = self._sequence + 1
        safe_payload = _json_value(payload, max_bytes=self.max_payload_bytes, name="payload")
        envelope = {
            "abi_version": ABI_VERSION,
            "schema_version": 1,
            "session_id": self.session_id,
            "adapter_id": self.adapter_id,
            "domain": self.domain,
            "sequence": next_sequence,
            "event_id": uuid.uuid4().hex,
            "correlation_id": decision_id,
            "monotonic_time_ns": monotonic_time_ns,
            "payload_type": kind,
            "payload": safe_payload,
        }
        canonical = json.dumps(envelope, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        envelope_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        previous = self._audit[-1].event_hash if self._audit else ("0" * 64)
        body = {
            "audit_sequence": next_sequence,
            "event_id": envelope["event_id"],
            "previous_event_hash": previous,
            "envelope_hash": envelope_hash,
            "event_kind": kind,
            "session_id": self.session_id,
            "adapter_id": self.adapter_id,
            "decision_id": decision_id,
            "verdict_id": verdict_id,
            "kernel_version": "covenant-python/2",
            "policy_profile_id": self.policy_profile_id,
        }
        body_bytes = json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        event_hash = hashlib.sha256(bytes.fromhex(previous) + body_bytes).hexdigest()
        event = CovenantAuditEvent(event_hash=event_hash, **body)
        if self._audit_store is not None:
            self._audit_store.append(event)
        self._audit.append(event)
        self._sequence = next_sequence
        self._last_monotonic_time_ns = monotonic_time_ns
        return event

    def observe(
        self,
        observation_id: str,
        source_id: str,
        source_kind: str,
        content_type: str,
        content: Any,
        provenance: Mapping[str, Any],
        *,
        observed_sequence: int,
        monotonic_time_ns: int,
        declared_confidence: Optional[float] = None,
        calibration_profile_id: Optional[str] = None,
    ) -> Mapping[str, Any]:
        oid = _nonempty(observation_id, "observation_id")
        if oid in self._observations:
            raise ValueError("duplicate observation_id")
        source = _nonempty(source_id, "source_id")
        if not isinstance(source_kind, str) or source_kind not in SOURCE_KINDS:
            raise ValueError("unsupported source_kind")
        ctype = _nonempty(content_type, "content_type")
        if isinstance(observed_sequence, bool) or not isinstance(observed_sequence, int) or observed_sequence < 0:
            raise ValueError("observed_sequence must be a non-negative integer")
        prov = _json_value(provenance, max_bytes=self.max_payload_bytes, name="provenance")
        if not isinstance(prov, dict):
            raise TypeError("provenance must be a mapping")
        integrity = prov.get("integrity_status", "UNKNOWN")
        if integrity not in INTEGRITY_STATES:
            raise ValueError("invalid provenance integrity_status")
        parents = prov.get("parent_observation_ids", [])
        if not isinstance(parents, list) or any(not isinstance(parent, str) or not parent.strip() for parent in parents):
            raise ValueError("parent_observation_ids must be a list of non-empty observation IDs")
        if len(set(parents)) != len(parents):
            raise ValueError("duplicate provenance parent reference")
        if oid in parents:
            raise ValueError("provenance cycle detected")
        if any(parent not in self._observations for parent in parents):
            raise ValueError("provenance parent reference does not resolve")
        parent_depths = [self._provenance_depth(parent, set()) for parent in parents]
        provenance_depth = 1 + max(parent_depths, default=0)
        if provenance_depth > MAX_PROVENANCE_DEPTH:
            raise ValueError("provenance chain exceeds maximum depth of 10")
        prov["parent_observation_ids"] = list(parents)
        record = {
            "observation_id": oid,
            "source_id": source,
            "source_kind": source_kind,
            "observed_sequence": observed_sequence,
            "content_type": ctype,
            "content": _json_value(content, max_bytes=self.max_payload_bytes, name="content"),
            "provenance": prov,
            "declared_confidence": _confidence(declared_confidence, "declared_confidence"),
            "calibration_profile_id": calibration_profile_id,
        }
        self._record("OBSERVATION", record, monotonic_time_ns)
        self._observations[oid] = record
        return json.loads(json.dumps(record, ensure_ascii=False, allow_nan=False))


    def _provenance_depth(self, observation_id: str, visiting: set) -> int:
        """Return graph depth while defensively detecting cycles in stored state."""
        if observation_id in visiting:
            raise ValueError("provenance cycle detected")
        observation = self._observations.get(observation_id)
        if observation is None:
            raise ValueError("provenance parent reference does not resolve")
        next_visiting = set(visiting)
        next_visiting.add(observation_id)
        parents = observation["provenance"].get("parent_observation_ids", [])
        return 1 + max(
            (self._provenance_depth(parent, next_visiting) for parent in parents),
            default=0,
        )

    def propose(
        self,
        decision_id: str,
        based_on_observation_ids: Sequence[str],
        action_type: str,
        action_schema_version: int,
        action_payload: Mapping[str, Any],
        constraints_profile_id: str,
        *,
        evidence_refs: Sequence[str] = (),
        adapter_confidence: Optional[float] = None,
        monotonic_time_ns: int,
    ) -> Mapping[str, Any]:
        did = _nonempty(decision_id, "decision_id")
        if did in self._proposals:
            raise ValueError("duplicate decision_id")
        if not isinstance(based_on_observation_ids, (list, tuple)) or not based_on_observation_ids:
            raise ValueError("based_on_observation_ids must not be empty")
        observation_ids = tuple(_nonempty(x, "observation_id") for x in based_on_observation_ids)
        if len(set(observation_ids)) != len(observation_ids):
            raise ValueError("duplicate observation reference")
        if any(x not in self._observations for x in observation_ids):
            raise ValueError("proposal references an unknown observation")
        refs = tuple(_nonempty(x, "evidence_ref") for x in evidence_refs)
        if any(x not in self._observations for x in refs):
            raise ValueError("evidence_refs must resolve within this session")
        if isinstance(action_schema_version, bool) or not isinstance(action_schema_version, int) or action_schema_version < 1:
            raise ValueError("action_schema_version must be a positive integer")
        action = _json_value(action_payload, max_bytes=self.max_payload_bytes, name="action_payload")
        if not isinstance(action, dict) or not action:
            raise ValueError("action_payload must be a non-empty mapping")
        proposal = {
            "decision_id": did,
            "based_on_observation_ids": observation_ids,
            "action_type": _nonempty(action_type, "action_type"),
            "action_schema_version": action_schema_version,
            "action_payload": action,
            "evidence_refs": refs,
            "adapter_confidence": _confidence(adapter_confidence, "adapter_confidence"),
            "constraints_profile_id": _nonempty(constraints_profile_id, "constraints_profile_id"),
        }
        self._record("PROPOSAL", proposal, monotonic_time_ns, decision_id=did)
        self._proposals[did] = proposal
        return json.loads(json.dumps(proposal, ensure_ascii=False, allow_nan=False))

    def verify(self, decision_id: str, *, monotonic_time_ns: int) -> CovenantVerdict:
        did = _nonempty(decision_id, "decision_id")
        if did not in self._proposals:
            raise ValueError("unknown decision_id")
        if did in self._verdicts:
            raise ValueError("decision already has a verdict")
        proposal = self._proposals[did]
        checks: List[Mapping[str, Any]] = []
        statuses = []

        # Assess every referenced observation and every ancestor, not only the
        # leaf record. A VERIFIED child cannot erase a FAILED/UNKNOWN ancestor.
        # Include both decision inputs and explicit evidence refs so callers
        # cannot bypass lineage checks by placing a tainted item only in refs.
        roots = tuple(dict.fromkeys(
            proposal["based_on_observation_ids"] + proposal["evidence_refs"]
        ))
        lineage_ids: List[str] = []
        seen = set()
        visiting = set()
        cycle_nodes = set()

        def collect_lineage(observation_id: str) -> None:
            # A global seen set avoids duplicate work across shared ancestors;
            # a separate active recursion set detects back-edges (cycles).
            if observation_id in visiting:
                cycle_nodes.add(observation_id)
                return
            if observation_id in seen:
                return
            observation = self._observations.get(observation_id)
            if observation is None:
                raise ValueError("provenance reference does not resolve")
            seen.add(observation_id)
            visiting.add(observation_id)
            for parent_id in observation["provenance"].get("parent_observation_ids", []):
                collect_lineage(parent_id)
            visiting.remove(observation_id)
            lineage_ids.append(observation_id)

        for root_id in roots:
            collect_lineage(root_id)

        # Safety ordering: FAILED < UNKNOWN < VERIFIED. The worst status in
        # any branch governs the complete evidence lineage. A cycle is itself
        # an invalid provenance structure and therefore contributes FAIL.
        for oid in lineage_ids:
            integrity = self._observations[oid]["provenance"].get("integrity_status", "UNKNOWN")
            result = "PASS" if integrity == "VERIFIED" else "FAIL" if integrity == "FAILED" else "UNKNOWN"
            statuses.append(result)
            checks.append({
                "invariant_id": "observation_provenance:" + oid,
                "result": result,
                "evidence_refs": [oid],
                "explanation_code": "PROVENANCE_" + integrity,
            })
        for oid in sorted(cycle_nodes):
            statuses.append("FAIL")
            checks.append({
                "invariant_id": "provenance_cycle:" + oid,
                "result": "FAIL",
                "evidence_refs": [oid],
                "explanation_code": "PROVENANCE_CYCLE",
            })
        if "FAIL" in statuses:
            status, response = "REJECT", "ABORT"
        elif not statuses or "UNKNOWN" in statuses:
            status, response = "INDETERMINATE", "REQUEST_HUMAN_REVIEW"
        else:
            status, response = "ALLOW", "NONE"
        verdict = CovenantVerdict(
            verdict_id=uuid.uuid4().hex,
            decision_id=did,
            status=status,
            checks=tuple(checks),
            required_adapter_response=response,
            policy_profile_id=self.policy_profile_id,
        )
        payload = {
            "verdict_id": verdict.verdict_id,
            "decision_id": did,
            "status": status,
            "checks": list(checks),
            "required_adapter_response": response,
        }
        self._record("VERDICT", payload, monotonic_time_ns, decision_id=did, verdict_id=verdict.verdict_id)
        self._verdicts[did] = verdict
        return verdict

    @property
    def audit_events(self) -> Tuple[CovenantAuditEvent, ...]:
        return tuple(self._audit)

    def verify_audit_chain(self) -> bool:
        previous = "0" * 64
        for index, event in enumerate(self._audit, start=1):
            if event.audit_sequence != index or event.previous_event_hash != previous:
                return False
            body = {
                "audit_sequence": event.audit_sequence,
                "event_id": event.event_id,
                "previous_event_hash": event.previous_event_hash,
                "envelope_hash": event.envelope_hash,
                "event_kind": event.event_kind,
                "session_id": event.session_id,
                "adapter_id": event.adapter_id,
                "decision_id": event.decision_id,
                "verdict_id": event.verdict_id,
                "kernel_version": event.kernel_version,
                "policy_profile_id": event.policy_profile_id,
            }
            encoded = json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
            expected = hashlib.sha256(bytes.fromhex(previous) + encoded).hexdigest()
            if event.event_hash != expected:
                return False
            previous = event.event_hash
        return True

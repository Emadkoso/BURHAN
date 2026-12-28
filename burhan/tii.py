"""TII 2.0 universal cognitive engine.

The implementation is deliberately domain-independent and standard-library-only.
It provides application-owned working state, bounded episodic/event histories,
size-limited knowledge and evidence collections, conditional predictions,
decisions, and JSON-compatible persistence.
"""

from __future__ import annotations

import json
import math
import os
import tempfile
import time
from collections import defaultdict, deque
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable, Deque, Dict, Iterable, List, Optional



from burhan.numeric import (
    clamp_finite_unit_interval,
    finite_float,
    optional_finite_float,
)


@dataclass
class Evidence:
    source: str
    evidence_level: str = "source_reported"
    confidence: float = 0.5
    observed_at: float = field(default_factory=time.time)
    ingested_at: float = field(default_factory=time.time)
    observed_tick: int = 0
    observed_sequence: int = 0
    ingested_tick: int = 0
    ingested_sequence: int = 0

    def __post_init__(self) -> None:
        self.confidence = clamp_finite_unit_interval(self.confidence, "confidence")
        self.observed_at = finite_float(self.observed_at, "observed_at")
        self.ingested_at = finite_float(self.ingested_at, "ingested_at")


@dataclass
class KnowledgeNode:
    node_id: str
    node_type: str
    properties: Dict[str, Any] = field(default_factory=dict)
    evidence: List[Evidence] = field(default_factory=list)
    confidence: float = 0.5
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    created_tick: int = 0
    created_sequence: int = 0
    updated_tick: int = 0
    updated_sequence: int = 0

    def __post_init__(self) -> None:
        self.confidence = clamp_finite_unit_interval(self.confidence, "confidence")
        self.created_at = finite_float(self.created_at, "created_at")
        self.updated_at = finite_float(self.updated_at, "updated_at")


@dataclass
class Relationship:
    relationship_id: str
    source_id: str
    relation_type: str
    target_id: str
    evidence: List[Evidence] = field(default_factory=list)
    confidence: float = 0.5
    recorded_at: float = field(default_factory=time.time)
    valid_from: Optional[float] = None
    valid_until: Optional[float] = None
    verified: bool = False
    recorded_tick: int = 0
    recorded_sequence: int = 0

    def __post_init__(self) -> None:
        self.confidence = clamp_finite_unit_interval(self.confidence, "confidence")
        self.recorded_at = finite_float(self.recorded_at, "recorded_at")
        self.valid_from = optional_finite_float(self.valid_from, "valid_from")
        self.valid_until = optional_finite_float(self.valid_until, "valid_until")


@dataclass
class Prediction:
    prediction_id: str
    statement: str
    domain: str
    target_variable: str
    forecast_horizon: Any
    probability: Optional[float]
    conditions: Dict[str, Any]
    resolution_criteria: Dict[str, Any]
    evidence_used: List[Evidence]
    confidence: float
    status: str = "open"
    actual_outcome: Any = None
    resolution_date: Optional[float] = None
    error_measurement: Optional[float] = None
    created_at: float = field(default_factory=time.time)
    created_tick: int = 0
    created_sequence: int = 0

    def __post_init__(self) -> None:
        self.confidence = clamp_finite_unit_interval(self.confidence, "confidence")
        if self.probability is not None:
            self.probability = clamp_finite_unit_interval(self.probability, "probability")
        self.created_at = finite_float(self.created_at, "created_at")
        self.resolution_date = optional_finite_float(
            self.resolution_date, "resolution_date"
        )
        self.error_measurement = optional_finite_float(
            self.error_measurement, "error_measurement"
        )


@dataclass
class Decision:
    decision_id: str
    goal: str
    alternatives: List[Dict[str, Any]]
    constraints: Dict[str, Any]
    evidence_used: List[Evidence]
    assumptions: Dict[str, Any]
    risks: Dict[str, Any]
    chosen_option: str
    reasons: List[str]
    reversible: bool
    outcome: Any = None
    evaluated_at: Optional[float] = None
    created_at: float = field(default_factory=time.time)
    created_tick: int = 0
    created_sequence: int = 0
    lifecycle_status: str = "proposed"
    authorization_status: str = "not_requested"
    affected_parties: List[str] = field(default_factory=list)
    predicted_outcomes: Dict[str, Any] = field(default_factory=dict)
    revision_links: List[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.created_at = finite_float(self.created_at, "created_at")
        self.evaluated_at = optional_finite_float(self.evaluated_at, "evaluated_at")
        if self.lifecycle_status not in {
            "proposed", "awaiting_approval", "authorized", "executing",
            "succeeded", "failed", "outcome_unknown", "rejected",
            "cancelled", "expired", "evaluated",
        }:
            raise ValueError("invalid decision lifecycle_status")
        if self.authorization_status not in {
            "not_requested", "pending", "authorized", "rejected", "expired", "cancelled",
        }:
            raise ValueError("invalid decision authorization_status")
        if not isinstance(self.affected_parties, list) or any(
            not isinstance(item, str) or not item.strip() for item in self.affected_parties
        ):
            raise ValueError("decision affected_parties must be non-empty string IDs")
        if not isinstance(self.predicted_outcomes, dict):
            raise ValueError("decision predicted_outcomes must be an object")
        if not isinstance(self.revision_links, list) or any(
            not isinstance(item, str) or not item.strip() for item in self.revision_links
        ):
            raise ValueError("decision revision_links must be non-empty decision IDs")


class TIIEngine:
    """Persistent, domain-independent cognitive state for TII 2.0."""

    version = "3.0"

    def __init__(
        self,
        *,
        ticks_per_game_day: int,
        seed: int = 42,
        memory_limit: int = 10000,
        persistence_path: Optional[str] = None,
    ) -> None:
        if isinstance(ticks_per_game_day, bool) or not isinstance(ticks_per_game_day, int):
            raise TypeError("ticks_per_game_day must be an integer")
        if ticks_per_game_day <= 0:
            raise ValueError("ticks_per_game_day must be positive")
        self.ticks_per_game_day = ticks_per_game_day
        self.current_tick = 0
        self.current_sequence = 0
        self.seed = seed
        self.memory_limit = max(1, int(memory_limit))
        self.persistence_path = Path(persistence_path) if persistence_path else None
        self.created_at = time.time()
        self.working_memory: Dict[str, Any] = {}
        # Durable, bounded fact-event ledger. Unlike working_memory, this survives
        # reset_episode(); it is serialized as part of the TII snapshot.
        self.fact_ledger: Deque[Dict[str, Any]] = deque(maxlen=self.memory_limit)
        self.fact_ledger_dropped = 0
        # Durable append-only decision lifecycle journal. The status projection
        # preserves each decision's current state even when old journal entries
        # are evicted by bounded retention.
        self.decision_events: Deque[Dict[str, Any]] = deque(maxlen=self.memory_limit)
        self.decision_event_dropped = 0
        self.decision_status: Dict[str, str] = {}
        # Durable canonical identity projections and their bounded audit history.
        self.entity_identity_state: Dict[str, Any] = {"entities": {}, "mentions": {}, "redirects": {}}
        self.entity_identity_events: Deque[Dict[str, Any]] = deque(maxlen=self.memory_limit)
        self.entity_identity_event_dropped = 0
        # Parsed semantic frames are retained independently of episode working memory.
        self.semantic_frame_ledger: Deque[Dict[str, Any]] = deque(maxlen=self.memory_limit)
        self.semantic_frame_event_dropped = 0
        self.semantic_frame_ledger_bytes = 0
        self.episodic_memory: Deque[Dict[str, Any]] = deque(maxlen=self.memory_limit)
        self.semantic_memory: Dict[str, KnowledgeNode] = {}
        self.procedural_memory: Dict[str, Dict[str, Any]] = {}
        self.temporal_memory: Deque[Dict[str, Any]] = deque(maxlen=self.memory_limit)
        self.evidence_memory: Dict[str, Evidence] = {}
        self.knowledge_nodes: Dict[str, KnowledgeNode] = {}
        self.relationships: Dict[str, Relationship] = {}
        self.predictions: Dict[str, Prediction] = {}
        self.decisions: Dict[str, Decision] = {}
        self.system_logs: Deque[Dict[str, Any]] = deque(maxlen=self.memory_limit)
        self.events: Deque[Dict[str, Any]] = deque(maxlen=self.memory_limit)
        if self.persistence_path is not None:
            target_path = self.persistence_path
            target_path.parent.mkdir(parents=True, exist_ok=True)
            if target_path.exists():
                data = json.loads(target_path.read_text(encoding="utf-8"))
                restored = self.from_dict(data)
                if restored.ticks_per_game_day != ticks_per_game_day:
                    raise ValueError("ticks_per_game_day does not match persisted TII snapshot")
                self.__dict__.update(restored.__dict__)
                self.persistence_path = target_path
        self._enforce_limits()

    @property
    def _sequence(self) -> int:
        """Compatibility view of the engine-wide monotonic sequence."""
        return self.current_sequence

    @_sequence.setter
    def _sequence(self, value: int) -> None:
        self.current_sequence = int(value)

    def advance_tick(self) -> int:
        self.current_tick += 1
        return self.current_tick

    def next_sequence(self) -> int:
        self.current_sequence += 1
        return self.current_sequence

    def _trim_mapping(self, mapping: Dict[str, Any], logical_key: Callable[[Any], tuple]) -> set:
        """Evict the oldest logical update; wall-clock diagnostics never participate."""
        excess = len(mapping) - self.memory_limit
        if excess <= 0:
            return set()
        ordered = sorted(mapping.items(), key=lambda item: logical_key(item[1]))
        removed = {key for key, _ in ordered[:excess]}
        for key in removed:
            mapping.pop(key, None)
        return removed

    def _enforce_limits(self) -> None:
        for node in self.knowledge_nodes.values():
            if len(node.evidence) > self.memory_limit:
                node.evidence = node.evidence[-self.memory_limit:]
        removed_nodes = self._trim_mapping(
            self.knowledge_nodes, lambda node: (node.updated_tick, node.updated_sequence)
        )
        for node_id in removed_nodes:
            self.semantic_memory.pop(node_id, None)
        for node_id in list(self.semantic_memory):
            if node_id not in self.knowledge_nodes:
                self.semantic_memory.pop(node_id, None)
        if removed_nodes:
            for relationship_id, relationship in list(self.relationships.items()):
                if relationship.source_id in removed_nodes or relationship.target_id in removed_nodes:
                    self.relationships.pop(relationship_id, None)
        self._trim_mapping(self.relationships, lambda item: (item.recorded_tick, item.recorded_sequence))
        # deque(maxlen=...) bounds retained history; track evictions explicitly.
        if self.fact_ledger.maxlen != self.memory_limit:
            while len(self.fact_ledger) > self.memory_limit:
                self.fact_ledger.popleft()
                self.fact_ledger_dropped += 1
            self.fact_ledger = deque(self.fact_ledger, maxlen=self.memory_limit)
        self._trim_mapping(self.evidence_memory, lambda item: (item.ingested_tick, item.ingested_sequence))
        self._trim_mapping(self.predictions, lambda item: (item.created_tick, item.created_sequence))
        self._trim_mapping(self.decisions, lambda item: (item.created_tick, item.created_sequence))
        for decision_id in list(self.decision_status):
            if decision_id not in self.decisions:
                self.decision_status.pop(decision_id, None)
        if self.decision_events.maxlen != self.memory_limit:
            while len(self.decision_events) > self.memory_limit:
                self.decision_events.popleft()
                self.decision_event_dropped += 1
            self.decision_events = deque(self.decision_events, maxlen=self.memory_limit)
        self._trim_mapping(
            self.procedural_memory,
            lambda item: (int(item.get("updated_tick", item.get("created_tick", 0))), int(item.get("updated_sequence", item.get("created_sequence", 0))),),
        )

    def _id(self, prefix: str) -> str:
        return f"{prefix}-{self.next_sequence()}"

    def set_goal(self, goal: str, context: Optional[Dict[str, Any]] = None) -> None:
        self.working_memory["goal"] = str(goal)
        self.working_memory["context"] = dict(context or {})

    def append_fact_event(self, event: Dict[str, Any]) -> Dict[str, Any]:
        """Append an idempotent, durable fact event outside episode working state."""
        if not isinstance(event, dict):
            raise TypeError("fact event must be a dictionary")
        required = (
            "event_id", "event_type", "entity", "slot", "fact_key", "value",
            "source", "evidence_level", "confidence", "turn_id",
            "recorded_at", "valid_from", "valid_until", "supersedes_event_id",
        )
        if any(key not in event for key in required):
            raise ValueError("fact event is missing required fields")
        event_id = event.get("event_id")
        if not isinstance(event_id, str) or not event_id.strip() or len(event_id) > 256:
            raise ValueError("fact event requires a non-empty event_id up to 256 characters")
        if event.get("event_type") not in {"assertion", "correction"}:
            raise ValueError("unsupported fact event type")
        for key in ("entity", "slot", "fact_key", "source", "evidence_level", "turn_id"):
            if not isinstance(event.get(key), str) or not event[key].strip():
                raise ValueError("fact event %s must be non-empty text" % key)
        for key, limit in (("entity", 128), ("slot", 128), ("fact_key", 260),
                           ("source", 128), ("evidence_level", 128), ("turn_id", 256)):
            if len(event[key]) > limit:
                raise ValueError("fact event %s exceeds its length limit" % key)
        if event["source"] not in {
            "user_input", "user_saved_memory", "host_verified_feedback", "verified_tool"
        }:
            raise ValueError("untrusted source cannot be promoted to a canonical fact")
        for key in ("confidence", "recorded_at", "valid_from", "valid_until"):
            if isinstance(event.get(key), bool):
                raise TypeError("fact event %s must not be boolean" % key)
        confidence = finite_float(event.get("confidence"), "fact confidence")
        if not 0.0 <= confidence <= 1.0:
            raise ValueError("fact confidence must be between 0 and 1")
        recorded_at = finite_float(event.get("recorded_at"), "fact recorded_at")
        valid_from = finite_float(event.get("valid_from"), "fact valid_from")
        valid_until = optional_finite_float(event.get("valid_until"), "fact valid_until")
        if min(recorded_at, valid_from) < 0:
            raise ValueError("fact timestamps must be non-negative")
        if valid_until is not None and (valid_until < 0 or valid_until <= valid_from):
            raise ValueError("fact valid_until must be later than valid_from")
        value = event.get("value")
        if not isinstance(value, (str, int, float, bool)) or not str(value).strip():
            raise ValueError("fact event value must be a non-empty scalar")
        if isinstance(value, float) and not math.isfinite(value):
            raise ValueError("fact event numeric value must be finite")
        if len(str(value)) > 4096:
            raise ValueError("fact event value exceeds 4096 characters")
        expected_key = (
            "pet_name" if event["entity"] == "pet" and event["slot"] == "pet_name"
            else "%s::%s" % (event["entity"], event["slot"])
        )
        if event["fact_key"] != expected_key:
            raise ValueError("fact event key does not match entity and slot")
        supersedes = event.get("supersedes_event_id")
        if event["event_type"] == "correction" and (
            not isinstance(supersedes, str) or not supersedes.strip() or len(supersedes) > 256
        ):
            raise ValueError("correction event must identify the superseded event")
        if event["event_type"] == "assertion" and supersedes is not None:
            raise ValueError("assertion event cannot supersede another event")
        evidence_node_id = event.get("evidence_node_id")
        if evidence_node_id is not None and (
            not isinstance(evidence_node_id, str) or not evidence_node_id.strip()
            or len(evidence_node_id) > 256
        ):
            raise ValueError("evidence_node_id must be non-empty text up to 256 characters")
        stored = dict(event)
        stored["confidence"] = confidence
        stored["recorded_at"] = recorded_at
        stored["valid_from"] = valid_from
        stored["valid_until"] = valid_until
        prior = next(
            (item for item in self.fact_ledger if item.get("event_id") == event_id),
            None,
        )
        supplied_sequence = event.get("recorded_sequence")
        if supplied_sequence is None and prior is not None:
            stored["recorded_sequence"] = prior.get("recorded_sequence")
        elif supplied_sequence is None:
            stored["recorded_sequence"] = self.next_sequence()
        else:
            if (
                isinstance(supplied_sequence, bool)
                or not isinstance(supplied_sequence, int)
                or supplied_sequence < 1
            ):
                raise ValueError("fact recorded_sequence must be a positive integer")
            stored["recorded_sequence"] = supplied_sequence
            self.current_sequence = max(self.current_sequence, supplied_sequence)
        if prior is not None:
            if prior != stored:
                raise ValueError("fact event ID collision")
            return dict(prior)
        if len(self.fact_ledger) >= self.memory_limit:
            self.fact_ledger.popleft()
            self.fact_ledger_dropped += 1
        self.fact_ledger.append(stored)
        return dict(stored)

    def observe(
        self,
        entity_id: str,
        properties: Optional[Dict[str, Any]] = None,
        source: str = "observation",
        evidence_level: str = "source_reported",
        confidence: float = 0.5,
        node_type: str = "Entity",
        event_time: Optional[float] = None,
    ) -> KnowledgeNode:
        confidence = clamp_finite_unit_interval(confidence, "confidence")
        if event_time is not None:
            event_time = finite_float(event_time, "event_time")
        now = time.time()
        observed_sequence = self.next_sequence()
        ingested_sequence = self.next_sequence()
        evidence = Evidence(
            source=source,
            evidence_level=evidence_level,
            confidence=confidence,
            observed_at=event_time if event_time is not None else now,
            ingested_at=now,
            observed_tick=self.current_tick,
            observed_sequence=observed_sequence,
            ingested_tick=self.current_tick,
            ingested_sequence=ingested_sequence,
        )
        evidence_key = f"evidence-{ingested_sequence}"
        self.evidence_memory[evidence_key] = evidence

        existing = self.knowledge_nodes.get(entity_id)
        if existing is None:
            node = KnowledgeNode(
                node_id=entity_id,
                node_type=node_type,
                properties=dict(properties or {}),
                evidence=[evidence],
                confidence=confidence,
                created_at=now,
                updated_at=now,
                created_tick=self.current_tick,
                created_sequence=self.next_sequence(),
                updated_tick=self.current_tick,
                updated_sequence=self.next_sequence(),
            )
            self.knowledge_nodes[entity_id] = node
            self.semantic_memory[entity_id] = node
        else:
            previous = dict(existing.properties)
            incoming = dict(properties or {})
            value_changed = any(
                previous.get(key) != value for key, value in incoming.items()
            )
            existing.properties.update(incoming)
            existing.evidence.append(evidence)
            # A changed fact is supported by the new evidence, not the superseded one.
            if value_changed:
                existing.confidence = confidence
            else:
                existing.confidence = max(existing.confidence, confidence)
            existing.updated_at = now
            existing.updated_tick = self.current_tick
            existing.updated_sequence = self.next_sequence()
            self._record_temporal(entity_id, previous, dict(existing.properties), now)
            node = existing
        self._record_event("observation", entity_id, dict(properties or {}), evidence, now)
        self._enforce_limits()
        return node

    def record_cei_supported_knowledge(self, unit: Any) -> KnowledgeNode:
        """Project one accepted CEI knowledge unit without overwriting prior facts.

        CEI provenance and epistemic status are retained as explicit properties.
        TII's generic confidence field is kept neutral and is not a truth score.
        """
        from burhan.cei.contracts import KnowledgeStateUnit

        if not isinstance(unit, KnowledgeStateUnit):
            raise TypeError("unit must be KnowledgeStateUnit")
        if (
            unit.epistemic_status != "SUPPORTED"
            or not unit.provenance_refs
            or not unit.supporting_evidence
            or unit.contradicting_evidence
        ):
            raise ValueError("only conflict-free SUPPORTED CEI units may enter TII")
        node_id = "cei-knowledge:" + unit.unit_id
        properties = {
            "subject": unit.subject,
            "predicate": unit.predicate,
            "object_value": unit.object_value,
            "epistemic_status": unit.epistemic_status,
            "scope": unit.scope,
            "valid_from": unit.valid_from,
            "valid_until": unit.valid_until,
            "observed_at": unit.observed_at,
            "provenance_refs": list(unit.provenance_refs),
            "supporting_evidence": list(unit.supporting_evidence),
            "revision_of": unit.revision_of,
        }
        existing = self.knowledge_nodes.get(node_id)
        if existing is not None:
            if existing.properties != properties:
                raise ValueError("CEI knowledge projection collision; refusing overwrite")
            return existing

        now = time.time()
        observed_sequence = self.next_sequence()
        ingested_sequence = self.next_sequence()
        evidence = Evidence(
            source="cei_learning_ledger",
            evidence_level="supported",
            confidence=0.5,
            observed_at=now,
            ingested_at=now,
            observed_tick=self.current_tick,
            observed_sequence=observed_sequence,
            ingested_tick=self.current_tick,
            ingested_sequence=ingested_sequence,
        )
        evidence_key = f"evidence-{ingested_sequence}"
        self.evidence_memory[evidence_key] = evidence
        node = KnowledgeNode(
            node_id=node_id,
            node_type="CEI_KNOWLEDGE_UNIT",
            properties=properties,
            evidence=[evidence],
            confidence=0.5,
            created_at=now,
            updated_at=now,
            created_tick=self.current_tick,
            created_sequence=self.next_sequence(),
            updated_tick=self.current_tick,
            updated_sequence=self.next_sequence(),
        )
        self.knowledge_nodes[node_id] = node
        self.semantic_memory[node_id] = node
        self._record_event("cei_learning_accepted", node_id, properties, evidence, now)
        self._enforce_limits()
        return node

    def connect(
        self,
        source_id: str,
        relation_type: str,
        target_id: str,
        evidence: Optional[Iterable[Evidence]] = None,
        confidence: float = 0.5,
        valid_from: Optional[float] = None,
        valid_until: Optional[float] = None,
        verified: bool = False,
    ) -> Relationship:
        relationship_id = self._id("relationship")
        relation = Relationship(
            relationship_id=relationship_id,
            source_id=source_id,
            relation_type=relation_type,
            target_id=target_id,
            evidence=list(evidence or []),
            confidence=confidence,
            recorded_tick=self.current_tick,
            recorded_sequence=self.next_sequence(),
            valid_from=valid_from,
            valid_until=valid_until,
            verified=verified,
        )
        self.relationships[relationship_id] = relation
        self._enforce_limits()
        return relation

    def _record_temporal(
        self,
        entity_id: str,
        previous: Dict[str, Any],
        current: Dict[str, Any],
        at: float,
    ) -> None:
        changed = {
            key: {
                "before": previous.get(key),
                "after": current.get(key),
                "superseded": True,
                "superseded_at": at,
                "superseded_tick": self.current_tick,
                "superseded_sequence": self.next_sequence(),
            }
            for key in sorted(set(previous) | set(current))
            if previous.get(key) != current.get(key)
        }
        if changed:
            self.temporal_memory.append(
                {
                    "entity_id": entity_id,
                    "changed": changed,
                    "recorded_at": at,
                    "recorded_tick": self.current_tick,
                    "recorded_sequence": self.next_sequence(),
                    "status": "superseded_history",
                }
            )

    def _record_event(
        self,
        event_type: str,
        entity_id: str,
        data: Dict[str, Any],
        evidence: Evidence,
        at: float,
    ) -> None:
        record = {
            "event_id": self._id("event"),
            "event_type": event_type,
            "entity_id": entity_id,
            "data": data,
            "evidence": asdict(evidence),
            "recorded_at": at,
            "recorded_tick": self.current_tick,
            "recorded_sequence": self.next_sequence(),
        }
        self.events.append(record)
        self.episodic_memory.append(record)

    def record_procedure(
        self,
        name: str,
        steps: List[str],
        success_criteria: Optional[Dict[str, Any]] = None,
        failure_conditions: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        existing = self.procedural_memory.get(name)
        created_tick = int(existing["created_tick"]) if existing is not None else self.current_tick
        created_sequence = int(existing["created_sequence"]) if existing is not None else self.next_sequence()
        procedure = {
            "name": name,
            "steps": list(steps),
            "success_criteria": dict(success_criteria or {}),
            "failure_conditions": list(failure_conditions or []),
            "uses": int(existing.get("uses", 0)) if existing else 0,
            "successes": int(existing.get("successes", 0)) if existing else 0,
            "failures": int(existing.get("failures", 0)) if existing else 0,
            "updated_at": time.time(),
            "created_tick": created_tick,
            "created_sequence": created_sequence,
            "updated_tick": self.current_tick,
            "updated_sequence": self.next_sequence(),
        }
        self.procedural_memory[name] = procedure
        self._enforce_limits()
        return procedure

    def record_prediction(
        self,
        statement: str,
        domain: str,
        target_variable: str,
        forecast_horizon: Any,
        probability: Optional[float],
        conditions: Optional[Dict[str, Any]],
        resolution_criteria: Optional[Dict[str, Any]],
        evidence_used: Optional[List[Evidence]] = None,
        confidence: float = 0.5,
    ) -> Prediction:
        if probability is not None:
            probability = clamp_finite_unit_interval(probability, "probability")
        prediction = Prediction(
            prediction_id=self._id("prediction"),
            statement=statement,
            domain=domain,
            target_variable=target_variable,
            forecast_horizon=forecast_horizon,
            probability=probability,
            conditions=dict(conditions or {}),
            resolution_criteria=dict(resolution_criteria or {}),
            evidence_used=list(evidence_used or []),
            confidence=clamp_finite_unit_interval(confidence, "confidence"),
            created_tick=self.current_tick,
            created_sequence=self.next_sequence(),
        )
        self.predictions[prediction.prediction_id] = prediction
        self._enforce_limits()
        return prediction

    def resolve_prediction(
        self,
        prediction_id: str,
        actual_outcome: Any,
        error_measurement: Optional[float] = None,
    ) -> Prediction:
        prediction = self.predictions[prediction_id]
        prediction.actual_outcome = actual_outcome
        prediction.resolution_date = time.time()
        prediction.status = "resolved"
        prediction.error_measurement = optional_finite_float(
            error_measurement, "error_measurement"
        )
        return prediction

    def make_decision(
        self,
        goal: str,
        alternatives: List[Dict[str, Any]],
        chosen_option: str,
        reasons: Optional[List[str]] = None,
        constraints: Optional[Dict[str, Any]] = None,
        evidence_used: Optional[List[Evidence]] = None,
        assumptions: Optional[Dict[str, Any]] = None,
        risks: Optional[Dict[str, Any]] = None,
        reversible: bool = True,
        affected_parties: Optional[List[str]] = None,
        predicted_outcomes: Optional[Dict[str, Any]] = None,
        revision_links: Optional[List[str]] = None,
        evidence_refs: Optional[List[str]] = None,
        actor: str = "decision_engine",
        proposal_payload: Optional[Dict[str, Any]] = None,
    ) -> Decision:
        if affected_parties is not None and not isinstance(affected_parties, (list, tuple)):
            raise TypeError("affected_parties must be a list or tuple")
        if revision_links is not None and not isinstance(revision_links, (list, tuple)):
            raise TypeError("revision_links must be a list or tuple")
        if predicted_outcomes is not None and not isinstance(predicted_outcomes, dict):
            raise TypeError("predicted_outcomes must be an object")
        parties = list(affected_parties or [])
        links = list(revision_links or [])
        if len(parties) > 64 or any(
            not isinstance(item, str) or not item.strip() or len(item) > 256
            for item in parties
        ):
            raise ValueError("affected_parties must contain up to 64 non-empty IDs")
        if len(links) > 64 or any(
            not isinstance(item, str) or not item.strip() or len(item) > 256
            for item in links
        ):
            raise ValueError("revision_links must contain up to 64 non-empty decision IDs")
        outcomes = dict(predicted_outcomes or {})
        try:
            encoded_outcomes = json.dumps(
                outcomes, ensure_ascii=False, sort_keys=True, default=str, allow_nan=False,
            )
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("predicted_outcomes must be JSON serializable") from exc
        if len(encoded_outcomes) > 8192:
            raise ValueError("predicted_outcomes exceeds 8192 serialized characters")
        outcomes = json.loads(encoded_outcomes)
        if proposal_payload is not None and not isinstance(proposal_payload, dict):
            raise TypeError("proposal_payload must be an object")
        if not isinstance(actor, str) or not actor.strip() or len(actor) > 120:
            raise ValueError("decision actor must be non-empty text up to 120 characters")
        if evidence_refs is not None and (
            not isinstance(evidence_refs, (list, tuple))
            or len(evidence_refs) > 64
            or any(
                not isinstance(item, str) or not item.strip() or len(item) > 256
                for item in evidence_refs
            )
        ):
            raise ValueError("evidence_refs must contain up to 64 non-empty IDs")
        decision = Decision(
            decision_id=self._id("decision"),
            goal=goal,
            alternatives=list(alternatives),
            constraints=dict(constraints or {}),
            evidence_used=list(evidence_used or []),
            assumptions=dict(assumptions or {}),
            risks=dict(risks or {}),
            chosen_option=chosen_option,
            reasons=list(reasons or []),
            reversible=reversible,
            affected_parties=parties,
            predicted_outcomes=outcomes,
            revision_links=links,
            created_tick=self.current_tick,
            created_sequence=self.next_sequence(),
        )
        self.decisions[decision.decision_id] = decision
        self._enforce_limits()
        proposal = {"goal": goal, "chosen_option": chosen_option}
        if proposal_payload is not None:
            proposal.update(proposal_payload)
        self.record_decision_event(
            decision.decision_id, "proposed", actor=actor,
            payload=proposal, evidence_refs=evidence_refs,
        )
        return decision

    def record_decision_event(
        self,
        decision_id: str,
        status: str,
        *,
        actor: str,
        payload: Optional[Dict[str, Any]] = None,
        evidence_refs: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Append a validated decision lifecycle transition.

        This journal records what the host/runtime did; it does not prove that
        the decision was wise or that an external side effect happened exactly once.
        An interrupted 'executing' state requires host reconciliation.
        """
        if not isinstance(decision_id, str) or not decision_id.strip():
            raise ValueError("decision_id must be non-empty text")
        if decision_id not in self.decisions:
            raise KeyError("unknown decision_id")
        if not isinstance(actor, str) or not actor.strip() or len(actor) > 120:
            raise ValueError("decision actor must be non-empty text up to 120 characters")
        allowed = {
            "proposed", "awaiting_approval", "authorized", "executing",
            "succeeded", "failed", "outcome_unknown", "rejected",
            "cancelled", "expired", "evaluated",
        }
        if not isinstance(status, str) or status not in allowed:
            raise ValueError("unsupported decision status")
        if payload is not None and not isinstance(payload, dict):
            raise TypeError("decision payload must be an object")
        body = dict(payload or {})
        try:
            encoded = json.dumps(
                body, ensure_ascii=False, sort_keys=True, default=str, allow_nan=False,
            )
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("decision payload must be finite JSON data") from exc
        if len(encoded) > 8192:
            raise ValueError("decision payload exceeds 8192 serialized characters")
        # Store the canonical JSON value, not caller-owned mutable objects.
        body = json.loads(encoded)
        if evidence_refs is not None and not isinstance(evidence_refs, (list, tuple)):
            raise TypeError("evidence_refs must be a list or tuple")
        refs = list(evidence_refs or [])
        if len(refs) > 64 or any(
            not isinstance(item, str) or not item.strip() or len(item) > 256
            for item in refs
        ):
            raise ValueError("evidence_refs must contain up to 64 non-empty IDs")
        transitions = {
            None: {"proposed"},
            "proposed": {"awaiting_approval", "authorized", "rejected", "cancelled", "evaluated"},
            "awaiting_approval": {"authorized", "rejected", "cancelled", "expired"},
            "authorized": {"executing", "cancelled"},
            "executing": {"succeeded", "failed", "outcome_unknown"},
            "outcome_unknown": {"succeeded", "failed", "evaluated"},
            "succeeded": {"evaluated"},
            "failed": {"evaluated"},
        }
        previous = self.decision_status.get(decision_id)
        if status not in transitions.get(previous, set()):
            raise ValueError("invalid decision lifecycle transition: %s -> %s" % (previous, status))
        event = {
            "decision_id": decision_id,
            "previous_status": previous,
            "status": status,
            "actor": actor.strip(),
            "payload": body,
            "evidence_refs": refs,
            "recorded_at": time.time(),
            "recorded_tick": self.current_tick,
            "recorded_sequence": self.next_sequence(),
        }
        if len(self.decision_events) >= self.memory_limit:
            self.decision_events.popleft()
            self.decision_event_dropped += 1
        self.decision_events.append(event)
        self.decision_status[decision_id] = status
        decision = self.decisions[decision_id]
        decision.lifecycle_status = status
        authorization_projection = {
            "awaiting_approval": "pending",
            "authorized": "authorized",
            "rejected": "rejected",
            "expired": "expired",
            "cancelled": "cancelled",
        }
        if status in authorization_projection:
            decision.authorization_status = authorization_projection[status]
        return dict(event)

    def evaluate_decision(self, decision_id: str, outcome: Any) -> Decision:
        decision = self.decisions[decision_id]
        decision.outcome = outcome
        decision.evaluated_at = time.time()
        if decision_id not in self.decision_status:
            self.record_decision_event(decision_id, "proposed", actor="legacy_evaluator")
        self.record_decision_event(
            decision_id, "evaluated", actor="evaluator", payload={"outcome": outcome},
        )
        return decision

    def execute(
        self,
        action: Callable[[], Any],
        action_name: str = "action",
        test: Optional[Callable[[Any], bool]] = None,
    ) -> Dict[str, Any]:
        started = time.time()
        try:
            result = action()
            verified = bool(test(result)) if test is not None else None
            status = "success" if verified is not False else "verification_failed"
        except Exception as exc:
            result = None
            verified = False
            status = "failure"
            error = f"{type(exc).__name__}: {exc}"
        record = {
            "action": action_name,
            "status": status,
            "result": result,
            "verified": verified,
            "started_at": started,
            "finished_at": time.time(),
        }
        if status == "failure":
            record["error"] = error
        self.system_logs.append(record)
        return record

    def reset_episode(self) -> None:
        """Reset transient episode state while preserving learned knowledge."""
        self.working_memory = {}
        self.episodic_memory.clear()
        self.temporal_memory.clear()
        self.events.clear()
        self.system_logs.clear()

    def self_evaluate(self) -> Dict[str, Any]:
        unresolved = sum(
            1 for prediction in self.predictions.values() if prediction.status == "open"
        )
        contradictions = sum(
            1 for relationship in self.relationships.values()
            if relationship.relation_type == "contradicts"
        )
        return {
            "node_count": len(self.knowledge_nodes),
            "relationship_count": len(self.relationships),
            "open_predictions": unresolved,
            "contradictions": contradictions,
            "decision_count": len(self.decisions),
            "event_count": len(self.events),
            "verified_relationship_count": sum(
                1 for relationship in self.relationships.values() if relationship.verified
            ),
        }

    def consolidate(self) -> Dict[str, int]:
        """Consolidate useful working-state entries into episodic memory."""
        at = time.time()
        record = {
            "event_id": self._id("consolidation"),
            "event_type": "consolidation",
            "entity_id": "self",
            "data": dict(self.working_memory),
            "recorded_at": at,
            "recorded_tick": self.current_tick,
            "recorded_sequence": self.next_sequence(),
        }
        self.events.append(record)
        self.episodic_memory.append(record)
        return {
            "events": len(self.events),
            "knowledge_nodes": len(self.knowledge_nodes),
            "relationships": len(self.relationships),
            "predictions": len(self.predictions),
            "decisions": len(self.decisions),
        }

    def get_snapshot(self) -> Dict[str, Any]:
        return {
            "version": self.version,
            "schema_version": 6,
            "current_tick": self.current_tick,
            "current_sequence": self.current_sequence,
            "ticks_per_game_day": self.ticks_per_game_day,
            "seed": self.seed,
            "memory_limit": self.memory_limit,
            "created_at": self.created_at,
            "working_memory": dict(self.working_memory),
            "fact_ledger": [dict(record) for record in self.fact_ledger],
            "fact_ledger_dropped": self.fact_ledger_dropped,
            "decision_events": [dict(record) for record in self.decision_events],
            "decision_event_dropped": self.decision_event_dropped,
            "decision_status": dict(self.decision_status),
            "entity_identity_state": json.loads(json.dumps(self.entity_identity_state, ensure_ascii=False)),
            "entity_identity_events": [dict(record) for record in self.entity_identity_events],
            "entity_identity_event_dropped": self.entity_identity_event_dropped,
            "semantic_frame_ledger": [dict(record) for record in self.semantic_frame_ledger],
            "semantic_frame_event_dropped": self.semantic_frame_event_dropped,
            "episodic_memory": [dict(record) for record in self.episodic_memory],
            "semantic_memory": [asdict(node) for node in self.semantic_memory.values()],
            "procedural_memory": dict(self.procedural_memory),
            "temporal_memory": [dict(record) for record in self.temporal_memory],
            "evidence_memory": [asdict(item) for item in self.evidence_memory.values()],
            "knowledge_nodes": [asdict(node) for node in self.knowledge_nodes.values()],
            "relationships": [asdict(item) for item in self.relationships.values()],
            "predictions": [asdict(item) for item in self.predictions.values()],
            "decisions": [asdict(item) for item in self.decisions.values()],
            "system_logs": [dict(record) for record in self.system_logs],
            "events": [dict(record) for record in self.events],
            "self_evaluation": self.self_evaluate(),
        }

    def to_dict(self) -> Dict[str, Any]:
        return self.get_snapshot()

    def save(self, path: Optional[str] = None) -> Path:
        target = Path(path) if path else self.persistence_path
        if target is None:
            raise ValueError("No persistence path configured")
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(self.to_dict(), ensure_ascii=False, sort_keys=True)
        fd, temporary = tempfile.mkstemp(
            prefix=target.name + ".", suffix=".tmp", dir=str(target.parent)
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, str(target))
        except Exception:
            try:
                os.unlink(temporary)
            except OSError:
                pass
            raise
        return target

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TIIEngine":
        if not isinstance(data, dict):
            raise ValueError("SENTIENCE_ERR_CORRUPT_SNAPSHOT")
        if "schema_version" not in data:
            raise ValueError("SENTIENCE_ERR_LEGACY_FORMAT")
        schema_version = data["schema_version"]
        if schema_version is None:
            raise ValueError("SENTIENCE_ERR_CORRUPT_SNAPSHOT")
        if not isinstance(schema_version, int) or isinstance(schema_version, bool):
            raise ValueError("SENTIENCE_ERR_CORRUPT_SNAPSHOT")
        if schema_version < 3:
            raise ValueError("SENTIENCE_ERR_LEGACY_FORMAT")
        if schema_version > 6:
            raise ValueError("SENTIENCE_ERR_FUTURE_FORMAT")
        required = (
            "current_tick", "current_sequence", "ticks_per_game_day", "seed",
            "memory_limit", "created_at", "working_memory", "knowledge_nodes",
            "relationships", "predictions", "decisions", "evidence_memory",
            "events", "episodic_memory", "temporal_memory", "procedural_memory",
        )
        if any(key not in data for key in required):
            raise ValueError("SENTIENCE_ERR_CORRUPT_SNAPSHOT")
        if schema_version >= 4 and any(
            key not in data for key in ("fact_ledger", "fact_ledger_dropped")
        ):
            raise ValueError("SENTIENCE_ERR_CORRUPT_SNAPSHOT")
        if schema_version >= 5 and any(
            key not in data for key in (
                "decision_events", "decision_event_dropped", "decision_status"
            )
        ):
            raise ValueError("SENTIENCE_ERR_CORRUPT_SNAPSHOT")
        if schema_version >= 6 and any(
            key not in data for key in (
                "entity_identity_state", "entity_identity_events",
                "entity_identity_event_dropped", "semantic_frame_ledger",
                "semantic_frame_event_dropped",
            )
        ):
            raise ValueError("SENTIENCE_ERR_CORRUPT_SNAPSHOT")
        if any(
            isinstance(data[key], bool) or not isinstance(data[key], int)
            for key in ("current_tick", "current_sequence")
        ) or data["current_tick"] < 0 or data["current_sequence"] < 0:
            raise ValueError("SENTIENCE_ERR_CORRUPT_SNAPSHOT")
        try:
            engine = cls(
                ticks_per_game_day=data["ticks_per_game_day"],
                seed=int(data["seed"]),
                memory_limit=max(1, int(data["memory_limit"])),
            )
            engine.current_tick = int(data["current_tick"])
            engine.current_sequence = int(data["current_sequence"])
            if engine.current_tick < 0 or engine.current_sequence < 0:
                raise ValueError
            engine.created_at = finite_float(data["created_at"], "created_at")
            engine.working_memory = dict(data.get("working_memory", {}))
            raw_fact_ledger = data.get("fact_ledger", [])
            if not isinstance(raw_fact_ledger, list) or any(
                not isinstance(item, dict) for item in raw_fact_ledger
            ):
                raise ValueError
            dropped = data.get("fact_ledger_dropped", 0)
            if isinstance(dropped, bool) or not isinstance(dropped, int) or dropped < 0:
                raise ValueError
            engine.fact_ledger_dropped = dropped
            for fact_event in raw_fact_ledger:
                engine.append_fact_event(fact_event)

            def load_evidence(items: List[Dict[str, Any]]) -> List[Evidence]:
                for item in items:
                    if not all(key in item for key in (
                        "observed_tick", "observed_sequence", "ingested_tick", "ingested_sequence"
                    )):
                        raise ValueError
                return [Evidence(**item) for item in items]
            for record in data.get("knowledge_nodes", []):
                for key in ("created_tick", "created_sequence", "updated_tick", "updated_sequence"):
                    if key not in record:
                        raise ValueError
                evidence = load_evidence(record.get("evidence", []))
                node = KnowledgeNode(
                    node_id=record["node_id"], node_type=record["node_type"],
                    properties=dict(record.get("properties", {})), evidence=evidence,
                    confidence=float(record.get("confidence", 0.5)),
                    created_at=float(record.get("created_at", 0.0)),
                    updated_at=float(record.get("updated_at", 0.0)),
                    created_tick=int(record["created_tick"]),
                    created_sequence=int(record["created_sequence"]),
                    updated_tick=int(record["updated_tick"]),
                    updated_sequence=int(record["updated_sequence"]),
                )
                engine.knowledge_nodes[node.node_id] = node
                engine.semantic_memory[node.node_id] = node
            for record in data.get("relationships", []):
                if "recorded_tick" not in record or "recorded_sequence" not in record:
                    raise ValueError
                engine.relationships[record["relationship_id"]] = Relationship(
                    relationship_id=record["relationship_id"], source_id=record["source_id"],
                    relation_type=record["relation_type"], target_id=record["target_id"],
                    evidence=load_evidence(record.get("evidence", [])),
                    confidence=float(record.get("confidence", 0.5)),
                    recorded_at=float(record.get("recorded_at", 0.0)),
                    recorded_tick=int(record["recorded_tick"]),
                    recorded_sequence=int(record["recorded_sequence"]),
                    valid_from=record.get("valid_from"), valid_until=record.get("valid_until"),
                    verified=bool(record.get("verified", False)),
                )
            for record in data.get("predictions", []):
                if "created_tick" not in record or "created_sequence" not in record:
                    raise ValueError
                engine.predictions[record["prediction_id"]] = Prediction(**{
                    **record,
                    "evidence_used": load_evidence(record.get("evidence_used", [])),
                })
            for record in data.get("decisions", []):
                if "created_tick" not in record or "created_sequence" not in record:
                    raise ValueError
                engine.decisions[record["decision_id"]] = Decision(**{
                    **record,
                    "evidence_used": load_evidence(record.get("evidence_used", [])),
                })
            if schema_version >= 5:
                raw_decision_events = data.get("decision_events", [])
                raw_decision_status = data.get("decision_status", {})
                dropped_decisions = data.get("decision_event_dropped", 0)
                if (
                    not isinstance(raw_decision_events, list)
                    or any(not isinstance(item, dict) for item in raw_decision_events)
                    or not isinstance(raw_decision_status, dict)
                    or isinstance(dropped_decisions, bool)
                    or not isinstance(dropped_decisions, int)
                    or dropped_decisions < 0
                ):
                    raise ValueError
                allowed_statuses = {
                    "proposed", "awaiting_approval", "authorized", "executing",
                    "succeeded", "failed", "outcome_unknown", "rejected",
                    "cancelled", "expired", "evaluated",
                }
                for item in raw_decision_events:
                    if not all(key in item for key in (
                        "decision_id", "previous_status", "status", "actor",
                        "payload", "evidence_refs", "recorded_at",
                        "recorded_tick", "recorded_sequence",
                    )):
                        raise ValueError
                    if (
                        item["status"] not in allowed_statuses
                        or (item["previous_status"] is not None
                            and item["previous_status"] not in allowed_statuses)
                        or not isinstance(item["actor"], str)
                        or not isinstance(item["payload"], dict)
                        or not isinstance(item["evidence_refs"], list)
                        or isinstance(item["recorded_sequence"], bool)
                        or not isinstance(item["recorded_sequence"], int)
                        or item["recorded_sequence"] < 1
                        or item["recorded_sequence"] > engine.current_sequence
                    ):
                        raise ValueError
                if any(
                    key not in engine.decisions or value not in allowed_statuses
                    for key, value in raw_decision_status.items()
                ):
                    raise ValueError
                engine.decision_events.extend(dict(item) for item in raw_decision_events)
                engine.decision_event_dropped = dropped_decisions
                engine.decision_status = dict(raw_decision_status)
            if schema_version >= 6:
                identity_state = data.get("entity_identity_state")
                identity_events = data.get("entity_identity_events")
                frame_ledger = data.get("semantic_frame_ledger")
                identity_dropped = data.get("entity_identity_event_dropped")
                frame_dropped = data.get("semantic_frame_event_dropped")
                if (
                    not isinstance(identity_state, dict)
                    or set(identity_state) != {"entities", "mentions", "redirects"}
                    or any(not isinstance(identity_state[key], dict) for key in ("entities", "mentions", "redirects"))
                    or not isinstance(identity_events, list)
                    or len(identity_events) > engine.memory_limit
                    or any(not isinstance(item, dict) for item in identity_events)
                    or not isinstance(frame_ledger, list)
                    or len(frame_ledger) > engine.memory_limit
                    or any(not isinstance(item, dict) for item in frame_ledger)
                    or any(len(identity_state[key]) > engine.memory_limit for key in ("entities", "mentions", "redirects"))
                    or isinstance(identity_dropped, bool) or not isinstance(identity_dropped, int) or identity_dropped < 0
                    or isinstance(frame_dropped, bool) or not isinstance(frame_dropped, int) or frame_dropped < 0
                ):
                    raise ValueError
                identity_state_bytes = len(json.dumps(
                    identity_state, ensure_ascii=False, allow_nan=False
                ).encode("utf-8"))
                identity_event_bytes = len(json.dumps(
                    identity_events, ensure_ascii=False, allow_nan=False
                ).encode("utf-8"))
                frame_ledger_bytes = len(json.dumps(
                    frame_ledger, ensure_ascii=False, allow_nan=False
                ).encode("utf-8"))
                if (
                    identity_state_bytes > 32 * 1024 * 1024
                    or identity_event_bytes > 32 * 1024 * 1024
                    or frame_ledger_bytes > 8 * 1024 * 1024
                ):
                    raise ValueError
                engine.entity_identity_state = identity_state
                engine.entity_identity_events.extend(identity_events)
                engine.entity_identity_event_dropped = identity_dropped
                engine.semantic_frame_ledger.extend(frame_ledger)
                engine.semantic_frame_ledger_bytes = frame_ledger_bytes
                engine.semantic_frame_event_dropped = frame_dropped
                entity_ids = set(identity_state["entities"])
                for entity_id, entity in identity_state["entities"].items():
                    if (
                        not isinstance(entity, dict)
                        or entity.get("entity_id") != entity_id
                        or entity.get("status") not in {"active", "merged"}
                        or not isinstance(entity.get("label"), str)
                        or not entity["label"].strip()
                        or not isinstance(entity.get("entity_type"), str)
                        or not isinstance(entity.get("aliases"), list)
                        or any(not isinstance(alias, str) or not alias.strip() for alias in entity["aliases"])
                    ):
                        raise ValueError
                for mention_id, mention in identity_state["mentions"].items():
                    if (
                        not isinstance(mention, dict)
                        or mention.get("mention_id") != mention_id
                        or not all(isinstance(mention.get(key), str) and mention[key].strip()
                                   for key in ("frame_id", "turn_id", "local_entity_id", "label", "entity_type", "frame_digest"))
                        or len(mention["frame_digest"]) != 64
                        or any(char not in "0123456789abcdef" for char in mention["frame_digest"])
                    ):
                        raise ValueError
                    linked = mention.get("canonical_entity_id")
                    if linked is not None and linked not in entity_ids:
                        raise ValueError
                for source_id, target_id in identity_state["redirects"].items():
                    if source_id not in entity_ids or target_id not in entity_ids or source_id == target_id:
                        raise ValueError
                    if (
                        identity_state["entities"][source_id].get("status") != "merged"
                        or identity_state["entities"][source_id].get("merged_into") != target_id
                    ):
                        raise ValueError
                    seen_redirects = set()
                    current_id = source_id
                    while current_id in identity_state["redirects"]:
                        if current_id in seen_redirects:
                            raise ValueError
                        seen_redirects.add(current_id)
                        current_id = identity_state["redirects"][current_id]
                    if current_id not in entity_ids:
                        raise ValueError
                event_ids = set()
                for event in identity_events:
                    if (
                        not all(key in event for key in ("event_id", "event_type", "actor", "payload", "recorded_at"))
                        or not isinstance(event["event_id"], str) or not event["event_id"].strip()
                        or event["event_id"] in event_ids
                        or event["event_type"] not in {
                            "entity_registered", "mention_observed", "mention_linked",
                            "entities_merged", "mention_split",
                        }
                        or not isinstance(event["actor"], str) or not event["actor"].strip()
                        or not isinstance(event["payload"], dict)
                        or isinstance(event["recorded_at"], bool)
                        or not isinstance(event["recorded_at"], (int, float))
                        or not math.isfinite(float(event["recorded_at"]))
                        or event["recorded_at"] < 0
                        or isinstance(event.get("recorded_tick"), bool)
                        or not isinstance(event.get("recorded_tick"), int)
                        or event["recorded_tick"] < 0 or event["recorded_tick"] > engine.current_tick
                        or isinstance(event.get("recorded_sequence"), bool)
                        or not isinstance(event.get("recorded_sequence"), int)
                        or event["recorded_sequence"] < 1 or event["recorded_sequence"] > engine.current_sequence
                    ):
                        raise ValueError
                    event_ids.add(event["event_id"])
                frame_ids = set()
                for frame in frame_ledger:
                    if (
                        not all(key in frame for key in ("frame_id", "turn_id", "frame", "mention_ids"))
                        or not isinstance(frame["frame_id"], str) or not frame["frame_id"].strip()
                        or frame["frame_id"] in frame_ids
                        or not isinstance(frame["turn_id"], str) or not frame["turn_id"].strip()
                        or not isinstance(frame["frame"], dict)
                        or not isinstance(frame["mention_ids"], list)
                        or any(mention_id not in identity_state["mentions"] for mention_id in frame["mention_ids"])
                        or isinstance(frame.get("recorded_tick"), bool)
                        or not isinstance(frame.get("recorded_tick"), int)
                        or frame["recorded_tick"] < 0 or frame["recorded_tick"] > engine.current_tick
                        or isinstance(frame.get("recorded_sequence"), bool)
                        or not isinstance(frame.get("recorded_sequence"), int)
                        or frame["recorded_sequence"] < 1 or frame["recorded_sequence"] > engine.current_sequence
                    ):
                        raise ValueError
                    frame_ids.add(frame["frame_id"])
            for record in data.get("evidence_memory", []):
                for key in ("observed_tick", "observed_sequence", "ingested_tick", "ingested_sequence"):
                    if key not in record:
                        raise ValueError
                item = Evidence(**record)
                engine.evidence_memory[f"evidence-{item.ingested_sequence}"] = item
            for record in data.get("events", []) + data.get("episodic_memory", []):
                if "recorded_tick" not in record or "recorded_sequence" not in record:
                    raise ValueError
            for record in data.get("temporal_memory", []):
                if "recorded_tick" not in record or "recorded_sequence" not in record:
                    raise ValueError
            engine.episodic_memory.extend(data.get("episodic_memory", []))
            engine.temporal_memory.extend(data.get("temporal_memory", []))
            engine.system_logs.extend(data.get("system_logs", []))
            engine.events.extend(data.get("events", []))
            for name, record in data.get("procedural_memory", {}).items():
                if not all(key in record for key in ("created_tick", "created_sequence", "updated_tick", "updated_sequence")):
                    raise ValueError
                engine.procedural_memory[name] = dict(record)
            logical_sequences = [engine.current_sequence]
            for node in engine.knowledge_nodes.values():
                logical_sequences.extend((node.created_sequence, node.updated_sequence))
            for item in engine.relationships.values():
                logical_sequences.append(item.recorded_sequence)
            for item in engine.evidence_memory.values():
                logical_sequences.extend((item.observed_sequence, item.ingested_sequence))
            for item in engine.predictions.values():
                logical_sequences.append(item.created_sequence)
            for item in engine.decisions.values():
                logical_sequences.append(item.created_sequence)
            for item in engine.decision_events:
                logical_sequences.append(int(item["recorded_sequence"]))
            for item in engine.entity_identity_events:
                logical_sequences.append(int(item["recorded_sequence"]))
            for item in engine.semantic_frame_ledger:
                logical_sequences.append(int(item["recorded_sequence"]))
            for item in engine.procedural_memory.values():
                logical_sequences.extend((int(item["created_sequence"]), int(item["updated_sequence"])))
            for item in list(engine.events) + list(engine.episodic_memory) + list(engine.temporal_memory):
                logical_sequences.append(int(item["recorded_sequence"]))
            if any(sequence < 0 or sequence > engine.current_sequence for sequence in logical_sequences):
                raise ValueError
            engine._enforce_limits()
            return engine
        except (KeyError, TypeError, ValueError, OverflowError) as exc:
            if str(exc).startswith("SENTIENCE_ERR_"):
                raise
            raise ValueError("SENTIENCE_ERR_CORRUPT_SNAPSHOT") from exc

    @classmethod
    def load(cls, path: str) -> "TIIEngine":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        engine = cls.from_dict(data)
        engine.persistence_path = Path(path)
        return engine


# Public names for architecture components and backward-friendly discovery.
MemoryEngine = TIIEngine
KnowledgeGraphEngine = TIIEngine
EvidenceIntelligence = TIIEngine
TemporalStateEngine = TIIEngine
ScenarioEngine = TIIEngine
PredictionLedger = TIIEngine
DecisionEngine = TIIEngine
ExecutionEngine = TIIEngine
MetaCognitionEngine = TIIEngine
UniversalCognitiveArchitecture = TIIEngine
TII20 = TIIEngine

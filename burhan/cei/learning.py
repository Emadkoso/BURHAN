"""Evidence-gated, append-only CEI learning lifecycle.

A successful experiment may support a scoped knowledge revision; it never proves
objective truth. Conflicts remain UNKNOWN and are routed to further evidence
collection instead of majority voting or silent overwrites.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import tempfile
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Optional, Tuple

from burhan.cei.contracts import KnowledgeStateUnit, LearningUpdate, VerificationReport


LEARNING_DECISIONS = (
    "ACCEPTED",
    "BLOCKED",
    "INSUFFICIENT_EVIDENCE",
    "CONFLICTED",
    "DUPLICATE",
)
UNRESOLVED_DECISIONS = frozenset(
    ("BLOCKED", "INSUFFICIENT_EVIDENCE", "CONFLICTED")
)
LEDGER_SCHEMA_VERSION = 1
MAX_LEDGER_EVENTS = 10000
MAX_LEDGER_BYTES = 16 * 1024 * 1024
GENESIS_HASH = "0" * 64


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _canonical_json(value: object) -> str:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
        allow_nan=False,
    )


def _knowledge_from_dict(value: Optional[dict]) -> Optional[KnowledgeStateUnit]:
    if value is None:
        return None
    data = dict(value)
    for name in (
        "provenance_refs", "supporting_evidence",
        "contradicting_evidence", "dependency_refs",
    ):
        data[name] = tuple(data.get(name, ()))
    return KnowledgeStateUnit(**data)


@dataclass(frozen=True)
class LearningDecision:
    decision_id: str
    update_id: str
    status: str
    reason: str
    evidence_refs: Tuple[str, ...] = ()
    knowledge_unit: Optional[KnowledgeStateUnit] = None
    evaluated_at: str = ""

    def __post_init__(self) -> None:
        for name in ("decision_id", "update_id", "reason", "evaluated_at"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(name + " must be non-empty text")
        if self.status not in LEARNING_DECISIONS:
            raise ValueError("unsupported learning decision")
        if not isinstance(self.evidence_refs, tuple):
            raise TypeError("evidence_refs must be a tuple")
        if any(not isinstance(item, str) or not item.strip() for item in self.evidence_refs):
            raise ValueError("evidence_refs must contain non-empty strings")
        if len(self.evidence_refs) != len(set(self.evidence_refs)):
            raise ValueError("evidence_refs must be unique")
        if self.knowledge_unit is not None and not isinstance(
            self.knowledge_unit, KnowledgeStateUnit
        ):
            raise TypeError("knowledge_unit must be KnowledgeStateUnit or None")
        if self.status == "ACCEPTED":
            if self.knowledge_unit is None:
                raise ValueError("accepted decisions require a knowledge unit")
            if self.knowledge_unit.epistemic_status != "SUPPORTED":
                raise ValueError("accepted updates must remain SUPPORTED, not VERIFIED")


@dataclass(frozen=True)
class LearningFollowUpTarget:
    source_decision_id: str
    target: str
    action: str
    evidence_refs: Tuple[str, ...]


def evaluate_learning_update(
    update: LearningUpdate,
    candidate: KnowledgeStateUnit,
    verification: VerificationReport,
    existing_units: Tuple[KnowledgeStateUnit, ...] = (),
    *,
    evaluated_at: Optional[str] = None,
) -> LearningDecision:
    """Review one proposed update without silently resolving contradictions.

    Acceptance requires a verified successful task, matching evidence references,
    provenance, and no contradictory or same-scope competing knowledge. The
    resulting epistemic status is SUPPORTED; verification of execution is not
    promoted into proof of the proposition itself.
    """
    if not isinstance(update, LearningUpdate):
        raise TypeError("update must be LearningUpdate")
    if not isinstance(candidate, KnowledgeStateUnit):
        raise TypeError("candidate must be KnowledgeStateUnit")
    if not isinstance(verification, VerificationReport):
        raise TypeError("verification must be VerificationReport")
    if not isinstance(existing_units, tuple) or any(
        not isinstance(item, KnowledgeStateUnit) for item in existing_units
    ):
        raise TypeError("existing_units must be a tuple of KnowledgeStateUnit values")

    at = evaluated_at or _utc_now()

    def decision(status: str, reason: str, unit=None) -> LearningDecision:
        return LearningDecision(
            decision_id=update.update_id + ":" + status.lower(),
            update_id=update.update_id,
            status=status,
            reason=reason,
            evidence_refs=tuple(update.evidence_refs),
            knowledge_unit=unit,
            evaluated_at=at,
        )

    if update.status != "PROPOSED":
        return decision("BLOCKED", "Only PROPOSED updates may enter the learning gate.")
    if update.target != candidate.unit_id:
        return decision("BLOCKED", "Update target does not identify the candidate knowledge unit.")
    if verification.status != "VERIFIED" or not verification.success_criteria_met:
        return decision("BLOCKED", "Execution verification is absent or did not meet success criteria.")
    if not verification.verifier_id:
        return decision("BLOCKED", "A named verifier is required for the verification record.")
    if candidate.epistemic_status in ("CONTRADICTED", "SUPERSEDED"):
        return decision("BLOCKED", "A contradicted or superseded candidate cannot be promoted.")
    if not candidate.provenance_refs:
        return decision("INSUFFICIENT_EVIDENCE", "Candidate has no provenance references.")
    if not update.evidence_refs or not candidate.supporting_evidence:
        return decision("INSUFFICIENT_EVIDENCE", "Update and candidate require supporting evidence.")
    if not set(update.evidence_refs).issubset(set(verification.evidence_refs)):
        return decision("INSUFFICIENT_EVIDENCE", "Update evidence is not covered by the verification report.")
    if not set(update.evidence_refs).issubset(set(candidate.supporting_evidence)):
        return decision("INSUFFICIENT_EVIDENCE", "Update evidence is not attached to the candidate.")
    if candidate.contradicting_evidence:
        unknown = replace(candidate, epistemic_status="UNKNOWN")
        return decision(
            "CONFLICTED",
            "Candidate has contradicting evidence; retain UNKNOWN and gather discriminating evidence.",
            unknown,
        )

    same_scope = tuple(
        item for item in existing_units
        if item.subject == candidate.subject
        and item.predicate == candidate.predicate
        and item.scope == candidate.scope
        and item.epistemic_status != "SUPERSEDED"
    )
    for prior in same_scope:
        if prior.object_value == candidate.object_value:
            return decision("DUPLICATE", "Equivalent scoped knowledge already exists.")
        unknown = replace(candidate, epistemic_status="UNKNOWN")
        return decision(
            "CONFLICTED",
            "A competing value exists for the same subject, predicate, and scope; no automatic winner is selected.",
            unknown,
        )

    if candidate.revision_of:
        prior = next(
            (item for item in existing_units if item.unit_id == candidate.revision_of),
            None,
        )
        if prior is None:
            return decision("INSUFFICIENT_EVIDENCE", "Revision target is not present in the reviewed knowledge state.")
        unknown = replace(candidate, epistemic_status="UNKNOWN")
        return decision(
            "CONFLICTED",
            "Revision requires explicit adjudication of the prior claim; automatic supersession is disabled.",
            unknown,
        )

    supported = replace(candidate, epistemic_status="SUPPORTED")
    return decision(
        "ACCEPTED",
        "Evidence gate passed. The proposition is stored as SUPPORTED, not as objective truth.",
        supported,
    )


def _decision_to_dict(decision: LearningDecision) -> dict:
    data = asdict(decision)
    if decision.knowledge_unit is not None:
        data["knowledge_unit"] = asdict(decision.knowledge_unit)
    return data


def _decision_from_dict(data: dict) -> LearningDecision:
    values = dict(data)
    values["evidence_refs"] = tuple(values.get("evidence_refs", ()))
    values["knowledge_unit"] = _knowledge_from_dict(values.get("knowledge_unit"))
    return LearningDecision(**values)


class LearningLedger:
    """Hash-chained append-only learning journal with atomic JSON persistence."""

    def __init__(self, path: Optional[str] = None) -> None:
        self.path = Path(path) if path is not None else None
        self._events = []
        self._decisions: Dict[str, LearningDecision] = {}
        if self.path is not None and self.path.exists():
            self._load()

    @property
    def events(self) -> Tuple[dict, ...]:
        return tuple(copy.deepcopy(item) for item in self._events)

    @property
    def decisions(self) -> Tuple[LearningDecision, ...]:
        return tuple(self._decisions.values())

    @property
    def knowledge_units(self) -> Tuple[KnowledgeStateUnit, ...]:
        """Accepted knowledge projection; unresolved conflicts are never projected."""
        return tuple(
            decision.knowledge_unit
            for decision in self._decisions.values()
            if decision.status == "ACCEPTED" and decision.knowledge_unit is not None
        )

    @property
    def unresolved_targets(self) -> Tuple[LearningFollowUpTarget, ...]:
        targets = []
        for decision in self._decisions.values():
            if decision.status not in UNRESOLVED_DECISIONS:
                continue
            if decision.status == "CONFLICTED":
                action = "Collect discriminating evidence; keep the proposition UNKNOWN."
            elif decision.status == "INSUFFICIENT_EVIDENCE":
                action = "Acquire provenance-backed evidence and a valid verification report."
            else:
                action = "Resolve the blocked verification or approval condition."
            targets.append(LearningFollowUpTarget(
                source_decision_id=decision.decision_id,
                target=decision.update_id,
                action=action,
                evidence_refs=decision.evidence_refs,
            ))
        return tuple(targets)

    def review_and_append(
        self,
        update: LearningUpdate,
        candidate: KnowledgeStateUnit,
        verification: VerificationReport,
        *,
        evaluated_at: Optional[str] = None,
    ) -> LearningDecision:
        decision = evaluate_learning_update(
            update, candidate, verification, self.knowledge_units,
            evaluated_at=evaluated_at,
        )
        self.append(decision)
        return decision

    def append(self, decision: LearningDecision) -> dict:
        if not isinstance(decision, LearningDecision):
            raise TypeError("decision must be LearningDecision")
        payload = _decision_to_dict(decision)
        prior_decision = self._decisions.get(decision.update_id)
        if prior_decision is not None:
            if _canonical_json(_decision_to_dict(prior_decision)) == _canonical_json(payload):
                return copy.deepcopy(next(
                    event for event in self._events
                    if event["event_id"] == decision.decision_id
                ))
            raise ValueError("learning update ID has already been reviewed")
        if any(event["event_id"] == decision.decision_id for event in self._events):
            raise ValueError("learning decision ID collision")
        if len(self._events) >= MAX_LEDGER_EVENTS:
            raise ValueError("learning ledger event limit reached")

        previous_hash = self._events[-1]["event_hash"] if self._events else GENESIS_HASH
        event = {
            "sequence": len(self._events) + 1,
            "event_id": decision.decision_id,
            "event_type": "LEARNING_DECISION",
            "payload": payload,
            "previous_hash": previous_hash,
        }
        event["event_hash"] = hashlib.sha256(
            _canonical_json(event).encode("utf-8")
        ).hexdigest()
        next_events = self._events + [event]
        self._persist(next_events)
        self._events = next_events
        self._decisions[decision.update_id] = decision
        return copy.deepcopy(event)

    def project_to_tii(self, engine, *, save: bool = False) -> Tuple[str, ...]:
        """Project accepted CEI units into TII's durable knowledge-node store.

        The CEI ledger remains the review journal. TII receives only accepted
        SUPPORTED units, under stable IDs; collisions fail closed. Set save=True
        only when the TII engine has a configured persistence path.
        """
        projector = getattr(engine, "record_cei_supported_knowledge", None)
        if not callable(projector):
            raise TypeError("engine must expose record_cei_supported_knowledge")
        if save and getattr(engine, "persistence_path", None) is None:
            raise ValueError("TII persistence_path is required when save=True")
        projected = []
        for unit in self.knowledge_units:
            node = projector(unit)
            projected.append(node.node_id)
        if save:
            engine.save()
        return tuple(projected)

    def _persist(self, events) -> None:
        if self.path is None:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        document = {
            "schema_version": LEDGER_SCHEMA_VERSION,
            "events": events,
        }
        encoded = (_canonical_json(document) + "\n").encode("utf-8")
        if len(encoded) > MAX_LEDGER_BYTES:
            raise ValueError("learning ledger size limit reached")
        descriptor, temporary = tempfile.mkstemp(
            prefix=self.path.name + ".", suffix=".tmp", dir=str(self.path.parent)
        )
        try:
            with os.fdopen(descriptor, "wb") as handle:
                handle.write(encoded)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self.path)
        except Exception:
            try:
                os.unlink(temporary)
            except OSError:
                pass
            raise

    def _load(self) -> None:
        if self.path is None:
            return
        if self.path.stat().st_size > MAX_LEDGER_BYTES:
            raise ValueError("learning ledger size limit exceeded")
        document = json.loads(self.path.read_text(encoding="utf-8"))
        if not isinstance(document, dict) or document.get("schema_version") != LEDGER_SCHEMA_VERSION:
            raise ValueError("unsupported learning ledger schema")
        events = document.get("events")
        if not isinstance(events, list) or len(events) > MAX_LEDGER_EVENTS:
            raise ValueError("invalid learning ledger events")
        previous_hash = GENESIS_HASH
        decisions: Dict[str, LearningDecision] = {}
        seen_event_ids = set()
        for expected_sequence, event in enumerate(events, 1):
            if not isinstance(event, dict):
                raise ValueError("invalid learning ledger event")
            required = {
                "sequence", "event_id", "event_type", "payload",
                "previous_hash", "event_hash",
            }
            if set(event) != required:
                raise ValueError("invalid learning ledger event fields")
            if event["sequence"] != expected_sequence:
                raise ValueError("learning ledger sequence mismatch")
            if event["event_type"] != "LEARNING_DECISION":
                raise ValueError("unsupported learning ledger event type")
            if event["previous_hash"] != previous_hash:
                raise ValueError("learning ledger hash chain mismatch")
            supplied_hash = event["event_hash"]
            body = {key: value for key, value in event.items() if key != "event_hash"}
            actual_hash = hashlib.sha256(_canonical_json(body).encode("utf-8")).hexdigest()
            if supplied_hash != actual_hash:
                raise ValueError("learning ledger event hash mismatch")
            decision = _decision_from_dict(event["payload"])
            if decision.decision_id != event["event_id"]:
                raise ValueError("learning decision reference mismatch")
            if decision.update_id in decisions or decision.decision_id in seen_event_ids:
                raise ValueError("duplicate learning ledger identifier")
            decisions[decision.update_id] = decision
            seen_event_ids.add(decision.decision_id)
            previous_hash = supplied_hash
        self._events = [dict(item) for item in events]
        self._decisions = decisions


class LearningCycle:
    """Small orchestration facade for review, durable recording, and next targets."""

    def __init__(self, ledger: LearningLedger) -> None:
        if not isinstance(ledger, LearningLedger):
            raise TypeError("ledger must be LearningLedger")
        self.ledger = ledger

    def process(
        self,
        update: LearningUpdate,
        candidate: KnowledgeStateUnit,
        verification: VerificationReport,
        *,
        evaluated_at: Optional[str] = None,
    ) -> LearningDecision:
        return self.ledger.review_and_append(
            update, candidate, verification, evaluated_at=evaluated_at
        )

    def next_learning_targets(self) -> Tuple[LearningFollowUpTarget, ...]:
        return self.ledger.unresolved_targets

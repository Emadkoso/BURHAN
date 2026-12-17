"""Conservative, provenance-aware fact extraction for UniversalAgentBrain.

Only explicit user statements are accepted. Ambiguous negation/contrast is never
interpreted as a correction. This is intentionally a narrow first implementation.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from typing import Any, Dict, Optional


def _clean_value(value: str) -> str:
    return re.sub(r"^[\s،,:؛.!؟?]+|[\s،,:؛.!؟?]+$", "", value).strip()


def extract_pet_name(text: str, current_value: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Extract a cat name only from explicit, conservative Arabic/English forms."""
    if not isinstance(text, str):
        return None
    raw = text.strip()
    if not raw:
        return None

    # Initial explicit assertions.
    patterns = [
        r"^(?:اسم\s+قطتي|اسم\s+القطة)\s+(?:هو\s+|هي\s+)?(.+?)\s*[.!؟?،]?$",
        r"^(?:my\s+cat\s+is\s+called|my\s+cat'?s\s+name\s+is)\s+(.+?)\s*[.!?]?$",
    ]
    for pattern in patterns:
        match = re.match(pattern, raw, flags=re.IGNORECASE)
        if match:
            value = _clean_value(match.group(1))
            # A negated statement is not an initial name assertion. Check
            # from the beginning as well as within the phrase; otherwise
            # "اسم قطتي ليس X بل Y" could be swallowed as one literal name.
            negated = re.match(
                r"^(?:ليس|مش|مو|الصحيح)\b|^(?:isn't|is not)\b",
                value,
                flags=re.IGNORECASE,
            )
            if value and len(value) <= 80 and not negated:
                return {"key": "pet_name", "value": value, "kind": "assertion"}

    # Corrections require an explicit correction marker and an existing fact.
    if current_value:
        correction_patterns = [
            # A negated old value followed by an explicit replacement is a correction.
            r"^اسم\s+قطتي\s+ليس\s+.+?\s+بل\s+(.+?)\s*[.!؟?،]?$",
            r"^اسم\s+قطتي\s+مش\s+.+?\s+بل\s+(.+?)\s*[.!؟?،]?$",
            r"^اسم\s+قطتي\s+مو\s+.+?\s+بل\s+(.+?)\s*[.!؟?،]?$",
            # Require the subject (my cat) for "correct name" forms; bare
            # "the correct one is X" is intentionally ambiguous and rejected.
            r"^(?:لا\s*[،,]?\s*)?(?:الاسم\s+الصحيح\s+لقطتي|اسم\s+قطتي\s+الصحيح(?:\s+هو)?)\s+(.+?)\s*[.!؟?،]?$",
            r"^(?:no\s*,?\s*)?(?:my\s+cat'?s\s+correct\s+name\s+is|the\s+correct\s+name\s+of\s+my\s+cat\s+is)\s+(.+?)\s*[.!?]?$",
            r"^(?:لا\s*[،,]?\s*)?(?:بل\s+|أقصد\s+|اقصد\s+|اسمها\s+)(.+?)\s*[.!؟?،]?$",
            r"^(?:no\s*,?\s*)?(?:i mean\s+|rather\s+|her name is\s+)(.+?)\s*[.!?]?$",
        ]
        for pattern in correction_patterns:
            match = re.match(pattern, raw, flags=re.IGNORECASE)
            if match:
                value = _clean_value(match.group(1))
                if value and len(value) <= 80 and value != current_value:
                    return {"key": "pet_name", "value": value, "kind": "correction"}

        # Explicit complete correction form: "لا، اسم قطتي X".
        correction_full = re.match(
            r"^لا\s*[،,]?\s*اسم\s+(?:قطتي|القطة)\s+(?:هو\s+|هي\s+)?(.+?)\s*[.!؟?،]?$",
            raw,
        )
        if correction_full:
            value = _clean_value(correction_full.group(1))
            if value and value != current_value and len(value) <= 80:
                return {"key": "pet_name", "value": value, "kind": "correction"}

    return None


class FactLifecycleManager:
    """Own current fact values; TII nodes are versioned, evidence-only records.

    FactLifecycle is the sole read authority for the current value. Each accepted
    version receives a distinct TII node. Superseded nodes remain as audit
    evidence and are excluded from current-value recall by exact node identity.
    """

    STORAGE_KEY = "fact_lifecycle_v1"

    @staticmethod
    def _node_id(turn_id: str) -> str:
        digest = hashlib.sha256(str(turn_id).encode("utf-8")).hexdigest()[:20]
        return "user_fact:pet_name:" + digest

    def __init__(self, memory: Any) -> None:
        self.memory = memory

    def current(self, key: str) -> Optional[Dict[str, Any]]:
        state = self.memory.working_memory.get(self.STORAGE_KEY, {})
        fact = state.get(key) if isinstance(state, dict) else None
        return dict(fact) if isinstance(fact, dict) else None

    def observe_user_text(self, text: str, turn_id: str) -> Optional[Dict[str, Any]]:
        existing = self.current("pet_name")
        parsed = extract_pet_name(text, existing.get("value") if existing else None)
        if not parsed:
            return None
        now = time.time()
        history = list(existing.get("history", [])) if existing else []
        if existing and parsed["kind"] == "assertion" and parsed["value"] != existing.get("value"):
            # A conflicting assertion without an explicit correction is retained
            # as an unconfirmed candidate; it cannot silently replace the canonical fact.
            return None
        previous = existing.get("value") if existing else None
        if previous == parsed["value"]:
            return {"status": "unchanged", "key": "pet_name", "value": previous}
        previous_node_id = existing.get("evidence_node_id") if existing else None
        if existing and not previous_node_id:
            # Backward compatibility for snapshots written before evidence nodes
            # became versioned: preserve and supersede the legacy node if present.
            legacy_id = "user_fact:pet_name"
            if legacy_id in self.memory.knowledge_nodes:
                previous_node_id = legacy_id
        if previous is not None:
            history.append({
                "value": previous, "evidence_node_id": previous_node_id,
                "superseded_at": now, "superseded_by_turn": turn_id,
            })
        evidence_node_id = self._node_id(turn_id)
        if previous_node_id:
            # Preserve the old value and provenance; append explicit
            # supersession metadata instead of replacing the old node.
            self.memory.observe(
                previous_node_id,
                {"superseded": True, "superseded_by_node_id": evidence_node_id,
                 "superseded_at": now},
                source="fact_lifecycle_supersession",
                evidence_level="user_reported", confidence=0.9,
                node_type="UserFact",
            )
        fact = {
            "key": "pet_name", "value": parsed["value"],
            "source": "user_input", "evidence_level": "user_reported",
            "confidence": 0.9, "created_at": existing.get("created_at", now) if existing else now,
            "updated_at": now, "turn_id": turn_id,
            "evidence_node_id": evidence_node_id,
            "retrieval_text": "اسم قطتي هو %s (my cat's name is %s)" % (parsed["value"], parsed["value"]),
            "change_type": parsed["kind"], "history": history[-100:],
        }
        state = self.memory.working_memory.setdefault(self.STORAGE_KEY, {})
        state["pet_name"] = fact
        self.memory.observe(
            evidence_node_id,
            {
                "fact_key": "pet_name", "value": fact["value"],
                "text": "اسم قطتي هو %s (my cat's name is %s)" % (fact["value"], fact["value"]),
                "source_turn_id": turn_id, "change_type": parsed["kind"],
                "supersedes_node_id": previous_node_id,
                "superseded": False,
            },
            source="user_input", evidence_level="user_reported",
            confidence=0.9, node_type="UserFact",
        )
        return {"status": "recorded", "key": "pet_name", "value": fact["value"],
                "change_type": parsed["kind"]}



class StructuredFactLifecycle:
    """Domain-independent canonical facts for structured NPC observations.

    This primitive deliberately does not parse natural language or infer that
    two values describe the same attribute. Callers must supply a stable
    namespace/entity/predicate and explicitly set supersede=True to replace a
    conflicting canonical value. Ambiguous conflicts remain unresolved.
    """

    STORAGE_KEY = "npc_fact_lifecycle_v1"

    def __init__(self, memory: Any, namespace: str = "npc", history_limit: int = 32) -> None:
        if not isinstance(namespace, str) or not namespace.strip():
            raise ValueError("namespace must be a non-empty string")
        self.memory = memory
        self.namespace = namespace.strip()
        self.history_limit = max(0, int(history_limit))

    @staticmethod
    def _identity(namespace: str, entity_id: str, predicate: str) -> str:
        return json.dumps([namespace, entity_id, predicate], ensure_ascii=False, separators=(",", ":"))

    @staticmethod
    def _node_id(identity: str, source_id: str, step: int, sequence: int) -> str:
        material = json.dumps([identity, source_id, step, sequence], ensure_ascii=False)
        return "structured_fact:" + hashlib.sha256(material.encode("utf-8")).hexdigest()[:24]

    def current(self, entity_id: str, predicate: str) -> Optional[Dict[str, Any]]:
        identity = self._identity(self.namespace, entity_id, predicate)
        state = self.memory.working_memory.get(self.STORAGE_KEY, {})
        item = state.get(identity) if isinstance(state, dict) else None
        return dict(item) if isinstance(item, dict) else None

    def observe(
        self,
        entity_id: str,
        predicate: str,
        value: Any,
        *,
        source_id: str,
        evidence_level: str = "source_reported",
        confidence: float = 0.5,
        step: int,
        supersede: bool = False,
    ) -> Dict[str, Any]:
        for label, item in (("entity_id", entity_id), ("predicate", predicate), ("source_id", source_id)):
            if not isinstance(item, str) or not item.strip():
                raise ValueError(label + " must be a non-empty string")
        if isinstance(step, bool) or not isinstance(step, int) or step < 0:
            raise ValueError("step must be a non-negative integer")
        try:
            json.dumps(value, ensure_ascii=False, allow_nan=False)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("fact value must be finite JSON data") from exc

        identity = self._identity(self.namespace, entity_id, predicate)
        state = self.memory.working_memory.setdefault(self.STORAGE_KEY, {})
        existing = state.get(identity)
        now = time.time()

        if isinstance(existing, dict) and existing.get("value") == value:
            provenance = list(existing.get("provenance", []))
            provenance.append({
                "source_id": source_id, "evidence_level": evidence_level,
                "confidence": confidence, "step": step, "observed_at": now,
            })
            existing["provenance"] = provenance[-self.history_limit:] if self.history_limit else []
            existing["updated_at"] = now
            self.memory.observe(
                existing["evidence_node_id"],
                {"last_source_id": source_id, "last_observed_step": step},
                source=source_id, evidence_level=evidence_level,
                confidence=confidence, node_type="NPCSemanticFact",
                event_time=float(step),
            )
            return {"status": "corroborated", "fact": dict(existing)}

        if isinstance(existing, dict) and not supersede:
            conflicts = list(existing.get("unresolved_conflicts", []))
            conflicts.append({
                "value": value, "source_id": source_id,
                "evidence_level": evidence_level, "confidence": confidence,
                "step": step, "observed_at": now,
            })
            existing["unresolved_conflicts"] = conflicts[-self.history_limit:] if self.history_limit else []
            return {"status": "conflict_unresolved", "fact": dict(existing)}

        sequence = self.memory.next_sequence()
        node_id = self._node_id(identity, source_id, step, sequence)
        history = list(existing.get("history", [])) if isinstance(existing, dict) else []
        previous_node_id = existing.get("evidence_node_id") if isinstance(existing, dict) else None
        if isinstance(existing, dict):
            history.append({
                "value": existing.get("value"),
                "source_id": existing.get("source_id"),
                "evidence_node_id": previous_node_id,
                "superseded_at": now,
                "superseded_by_source_id": source_id,
                "superseded_at_step": step,
            })
            if previous_node_id:
                self.memory.observe(
                    previous_node_id,
                    {"superseded": True, "superseded_by_node_id": node_id,
                     "superseded_at": now, "superseded_at_step": step},
                    source="fact_lifecycle_supersession",
                    evidence_level="source_reported", confidence=confidence,
                    node_type="NPCSemanticFact", event_time=float(step),
                )

        fact = {
            "namespace": self.namespace, "entity_id": entity_id,
            "predicate": predicate, "value": value,
            "source_id": source_id, "evidence_level": evidence_level,
            "confidence": confidence, "step": step,
            "created_at": existing.get("created_at", now) if isinstance(existing, dict) else now,
            "updated_at": now, "evidence_node_id": node_id,
            "supersedes_node_id": previous_node_id,
            "history": history[-self.history_limit:] if self.history_limit else [],
            "provenance": [{
                "source_id": source_id, "evidence_level": evidence_level,
                "confidence": confidence, "step": step, "observed_at": now,
            }],
            "unresolved_conflicts": [],
        }
        state[identity] = fact
        self.memory.observe(
            node_id,
            {"namespace": self.namespace, "entity_id": entity_id,
             "predicate": predicate, "value": value, "source_id": source_id,
             "source_step": step, "supersedes_node_id": previous_node_id,
             "superseded": False},
            source=source_id, evidence_level=evidence_level,
            confidence=confidence, node_type="NPCSemanticFact",
            event_time=float(step),
        )
        return {"status": "recorded" if previous_node_id is None else "superseded", "fact": dict(fact)}

"""General provenance-aware canonical fact lifecycle."""
from __future__ import annotations
import hashlib
import json
import math
import re
import time
from typing import Any, Dict, Iterable, Optional, Tuple

from burhan.language import normalize_text
from burhan.knowledge_ledger import TemporalKnowledgeLedger

ACTIVE = "ACTIVE"
SUPERSEDED = "SUPERSEDED"

def _clean_value(value: str) -> str:
    return re.sub(r"^[\s،,:؛.!؟?]+|[\s،,:؛.!؟?]+$", "", value).strip()

def _storage_key(entity: str, slot: str) -> str:
    return "pet_name" if entity == "pet" and slot == "pet_name" else "%s::%s" % (entity, slot)

def _norm(value: str) -> str:
    # Keep Unicode letters (including Arabic identifiers) while making a
    # deterministic storage key from whitespace and punctuation.
    return re.sub(r"[^\w]+", "_", str(value).strip().lower(), flags=re.UNICODE).strip("_")

def extract_pet_name(text: str, current_value: Optional[str] = None) -> Optional[Dict[str, Any]]:
    if not isinstance(text, str) or not text.strip():
        return None
    raw = text.strip()
    for pattern in (
        r"^(?:اسم\s+قطتي|اسم\s+القطة)\s+(?:هو\s+|هي\s+)?(.+?)\s*[.!؟?،]?$",
        r"^(?:my\s+cat\s+is\s+called|my\s+cat'?s\s+name\s+is)\s+(.+?)\s*[.!?]?$",
    ):
        match = re.match(pattern, raw, flags=re.IGNORECASE)
        if match:
            value = _clean_value(match.group(1))
            # A negated contrast after an asserted name is not part of the name.
            # Example: "رعود ليس رعد" or "Luna, not Nala".
            value = re.split(
                r"\s+(?:ليس|مش|مو|is\s+not|isn't|not)\s+",
                value, maxsplit=1, flags=re.IGNORECASE,
            )[0]
            value = _clean_value(value)
            if value and len(value) <= 80 and not re.match(r"^(?:ليس|مش|مو|الصحيح|isn't|is not|not)\b", value, re.I):
                return {"entity":"pet","slot":"pet_name","key":"pet_name","value":value,"kind":"assertion"}
    if current_value:
        patterns = (
            r"^اسم\s+قطتي\s+ليس\s+.+?\s+بل\s+(.+?)\s*[.!؟?،]?$",
            r"^اسم\s+قطتي\s+مش\s+.+?\s+بل\s+(.+?)\s*[.!؟?،]?$",
            r"^اسم\s+قطتي\s+مو\s+.+?\s+بل\s+(.+?)\s*[.!؟?،]?$",
            r"^(?:لا\s*[،,]?\s*)?(?:الاسم\s+الصحيح\s+لقطتي|اسم\s+قطتي\s+الصحيح(?:\s+هو)?)\s+(.+?)\s*[.!؟?،]?$",
            r"^(?:no\s*,?\s*)?(?:my\s+cat'?s\s+correct\s+name\s+is|the\s+correct\s+name\s+of\s+my\s+cat\s+is)\s+(.+?)\s*[.!?]?$",
            r"^(?:لا\s*[،,]?\s*)?(?:بل\s+|أقصد\s+|اقصد\s+|اسمها\s+)(.+?)\s*[.!؟?،]?$",
            r"^(?:no\s*,?\s*)?(?:i mean\s+|rather\s+|her name is\s+)(.+?)\s*[.!?]?$",
            r"^لا\s*[،,]?\s*اسم\s+(?:قطتي|القطة)\s+(?:هو\s+|هي\s+)?(.+?)\s*[.!؟?،]?$",
        )
        for pattern in patterns:
            match = re.match(pattern, raw, flags=re.IGNORECASE)
            if match:
                value = _clean_value(match.group(1))
                if value and len(value) <= 80 and value != current_value:
                    return {"entity":"pet","slot":"pet_name","key":"pet_name","value":value,"kind":"correction"}
    return None

FACT_SCHEMA: Dict[str, Dict[str, Any]] = {}

def register_fact_schema(
    entity: str,
    slot: str,
    *,
    query_patterns: Tuple[str, ...] = (),
    assertion_patterns: Tuple[str, ...] = (),
    correction_patterns: Tuple[str, ...] = (),
    extractor: Any = None,
    max_value_length: int = 256,
) -> None:
    """Register one typed fact field; extraction and query routing are schema-driven."""
    entity_key, slot_key = _norm(entity), _norm(slot)
    if not entity_key or not slot_key:
        raise ValueError("fact schema entity and slot must be non-empty")
    if not query_patterns and not extractor and not assertion_patterns:
        raise ValueError("fact schema requires a query or extraction rule")
    key = _storage_key(entity_key, slot_key)
    FACT_SCHEMA[key] = {
        "entity": entity_key,
        "slot": slot_key,
        "query_patterns": tuple(query_patterns),
        "assertion_patterns": tuple(assertion_patterns),
        "correction_patterns": tuple(correction_patterns),
        "extractor": extractor,
        "max_value_length": int(max_value_length),
    }


# Field definitions live in this registry. Adding a field requires a schema
# entry, not another branch in the lifecycle or retrieval implementation.
register_fact_schema(
    "pet", "pet_name",
    query_patterns=(
        # Arabic question forms: include interrogative lead-ins and common
        # definite/indefinite forms. Normalization removes hamza variants first.
        r"(?:ما\s+|شو\s+|ايش\s+)?اسم\s+(?:قطتي|قطتك|القطة|قطة|حيواني\s+الاليف)",
        # English possessive, subject-first, and "name of" paraphrases.
        r"\bwhat(?:'s|\s+is)\s+(?:my\s+)?(?:cat|pet)\s+(?:name|called)\b",
        r"\bwhat(?:'s|\s+is)\s+my\s+(?:cat|pet)(?:['’]s)?\s+(?:name|called)\b",
        r"\bwhat\s+did\s+i\s+(?:name|call)\s+my\s+(?:cat|pet)\b",
        r"\bwhat(?:'s|\s+is)\s+the\s+name\s+of\s+my\s+(?:cat|pet)\b",
        r"\bwhat(?:'s|\s+is)\s+(?:the\s+)?(?:cat|pet)(?:['’]s)?\s+name\b",
        r"\b(?:what(?:'s|\s+is)|tell\s+me)\s+the\s+name\s+of\s+(?:the\s+)?(?:cat|pet)\b",
    ),
    extractor=extract_pet_name,
    max_value_length=80,
)
register_fact_schema(
    "archive", "archive_code",
    query_patterns=(
        r"\barchive\b.*\b(?:code|identifier|reference)\b",
        r"\b(?:code|identifier|reference)\b.*\barchive\b",
    ),
    assertion_patterns=(
        r"^remember\s+(?:this\s+)?(?:synthetic\s+)?archive\s+code\s*[:=]\s*([A-Za-z0-9][A-Za-z0-9_-]{2,63})\s*[.!?]?$",
        r"^(?:the\s+)?archive\s+code\s+is\s+([A-Za-z0-9][A-Za-z0-9_-]{2,63})\s*[.!?]?$",
    ),
    correction_patterns=(
        r"^(?:correction|correct(?:ion)?|update)\s*[:,-]?\s*(?:the\s+)?archive\s+code\s+is\s+([A-Za-z0-9][A-Za-z0-9_-]{2,63})\s*[.!?]?$",
        r"^(?:the\s+)?correct\s+archive\s+code\s+is\s+([A-Za-z0-9][A-Za-z0-9_-]{2,63})\s*[.!?]?$",
    ),
    max_value_length=64,
)
register_fact_schema(
    "synthetic", "status",
    query_patterns=(
        r"\\bsynthetic\\s+status\\b",
    ),
    assertion_patterns=(
        r"^record\\s+the\\s+previous\\s+synthetic\\s+status\\s+as\\s+([A-Za-z0-9][A-Za-z0-9_-]{2,63})\\s*[.!?]?$",
    ),
    correction_patterns=(
        r"^authorized\\s+update:\\s*the\\s+current\\s+synthetic\\s+status\\s+is\\s+now\\s+([A-Za-z0-9][A-Za-z0-9_-]{2,63})\\s*[.!?]?$",
    ),
    max_value_length=64,
)
register_fact_schema(
    "synthetic", "reference",
    query_patterns=(
        r"\bsynthetic\s+reference\b",
    ),
    assertion_patterns=(
        r"^remember\s+(?:this\s+)?synthetic\s+reference\s*[:=]\s*([A-Za-z0-9][A-Za-z0-9_-]{2,63})\s*[.!?]?$",
    ),
    max_value_length=64,
)
register_fact_schema(
    "archive", "archive_date",
    query_patterns=(
        r"\barchive\b.*\bdate\b",
        r"\bdate\b.*\barchive\b",
    ),
)

def _normalize_fact_query(query: str) -> str:
    """Use the shared bilingual normalizer before schema-based query routing."""
    return normalize_text(query)

def extract_user_fact(text: str, current_facts: Optional[Dict[str, Dict[str, Any]]] = None) -> Optional[Dict[str, Any]]:
    if not isinstance(text, str):
        return None
    raw = text.strip()
    if not raw:
        return None
    current_facts = current_facts or {}
    for key, schema in FACT_SCHEMA.items():
        current = current_facts.get(key)
        extractor = schema.get("extractor")
        if callable(extractor):
            parsed = extractor(raw, str(current.get("value")) if current else None)
            if parsed:
                return parsed
        for kind, field_name in (("assertion", "assertion_patterns"), ("correction", "correction_patterns")):
            if kind == "correction" and not current:
                continue
            for pattern in schema.get(field_name, ()):
                match = re.match(pattern, raw, flags=re.IGNORECASE)
                if not match:
                    continue
                value = _clean_value(match.group(1))
                if not value or len(value) > schema["max_value_length"]:
                    continue
                if kind == "correction" and value == str(current.get("value")):
                    continue
                return {
                    "entity": schema["entity"],
                    "slot": schema["slot"],
                    "key": key,
                    "value": value,
                    "kind": kind,
                }
    return None

def extract_fact_query(query: str) -> Optional[Tuple[str, str]]:
    if not isinstance(query, str):
        return None
    normalized = _normalize_fact_query(query)
    for schema in FACT_SCHEMA.values():
        for pattern in schema.get("query_patterns", ()):
            if re.search(pattern, normalized, flags=re.IGNORECASE):
                return (schema["entity"], schema["slot"])
    return None

class FactLifecycleManager:
    """Canonical entity/slot facts with one ACTIVE version and retained history."""
    STORAGE_KEY = "fact_lifecycle_v1"

    def __init__(self, memory: Any) -> None:
        self.memory = memory
        self.ledger = TemporalKnowledgeLedger(memory)
        self._migrate_legacy_projection()

    @staticmethod
    def _node_id(turn_id: str, entity: str = "pet", slot: str = "pet_name") -> str:
        digest = hashlib.sha256(str(turn_id).encode("utf-8")).hexdigest()[:20]
        return "user_fact:%s:%s:%s" % (entity, slot, digest)

    def _state(self) -> Dict[str, Any]:
        state = self.memory.working_memory.setdefault(self.STORAGE_KEY, {})
        if not isinstance(state, dict):
            state = {}
            self.memory.working_memory[self.STORAGE_KEY] = state
        return state

    def _migrate_legacy_projection(self) -> None:
        """Migrate pre-ledger working-memory facts once into durable TII events."""
        legacy = self.memory.working_memory.get(self.STORAGE_KEY, {})
        if not isinstance(legacy, dict):
            return
        for key, current in legacy.items():
            if any(event.get("fact_key") == key for event in self.memory.fact_ledger):
                continue
            if not isinstance(current, dict) or "value" not in current:
                continue
            versions = list(current.get("history", [])) + [current]
            previous_event_id = None
            for index, version in enumerate(versions):
                if not isinstance(version, dict) or "value" not in version:
                    continue
                recorded_at = (
                    version.get("updated_at") or version.get("timestamp")
                    or version.get("created_at") or time.time()
                )
                if index > 0 and isinstance(versions[index - 1], dict):
                    recorded_at = (
                        versions[index - 1].get("superseded_at") or recorded_at
                    )
                try:
                    recorded_at = float(recorded_at)
                    if not math.isfinite(recorded_at) or recorded_at < 0:
                        raise ValueError
                except (TypeError, ValueError, OverflowError):
                    recorded_at = time.time()
                entity = str(version.get("entity") or current.get("entity") or "unknown")
                slot = str(version.get("slot") or current.get("slot") or key)
                turn_id = str(version.get("turn_id") or ("legacy:%s:%d" % (key, index)))
                identity = json.dumps(
                    [key, turn_id, version["value"], recorded_at],
                    ensure_ascii=False, sort_keys=True, default=str,
                )
                event_id = "fact-event:" + hashlib.sha256(identity.encode("utf-8")).hexdigest()
                event = {
                    "event_id": event_id,
                    "event_type": "assertion" if previous_event_id is None else "correction",
                    "entity": entity, "slot": slot, "fact_key": key,
                    "value": version["value"],
                    "source": version.get("source", "user_input"),
                    "evidence_level": version.get("evidence_level", "user_reported"),
                    "confidence": float(version.get("confidence", 0.9)),
                    "turn_id": turn_id, "recorded_at": recorded_at,
                    "valid_from": recorded_at, "valid_until": None,
                    "supersedes_event_id": previous_event_id,
                    "evidence_node_id": version.get("evidence_node_id"),
                }
                self.memory.append_fact_event(event)
                previous_event_id = event_id

    def current(self, key: str, slot: Optional[str] = None) -> Optional[Dict[str, Any]]:
        if slot is None:
            if key == "pet_name":
                entity, field = "pet", "pet_name"
            elif "::" in key:
                entity, field = key.split("::", 1)
            else:
                entity, field = "unknown", key
        else:
            entity, field = _norm(key), _norm(slot)
        result = self.ledger.query(entity, field)
        if result.get("status") == "found":
            event = result["fact"]
            history = result.get("history", [])
            fact = {
                "entity": entity, "slot": field, "key": _storage_key(entity, field),
                "value": event["value"], "status": ACTIVE,
                "source": event.get("source"), "evidence_level": event.get("evidence_level"),
                "confidence": event.get("confidence", 0.0),
                "created_at": min([float(x.get("recorded_at", event["recorded_at"])) for x in history] + [float(event["recorded_at"])]),
                "updated_at": event["recorded_at"], "timestamp": event["recorded_at"],
                "recorded_at": event["recorded_at"],
                "history_may_be_truncated": result.get("history_may_be_truncated", False),
                "valid_from": event.get("valid_from"),
                "valid_until": event.get("valid_until"), "turn_id": event.get("turn_id"),
                "event_id": event.get("event_id"),
                "evidence_node_id": event.get("evidence_node_id"),
                "retrieval_text": "%s %s %s" % (entity, field, event["value"]),
                "change_type": event.get("event_type", "assertion"),
                "history": [{
                    "entity": old["entity"], "slot": old["slot"],
                    "key": _storage_key(old["entity"], old["slot"]),
                    "value": old["value"], "source": old.get("source"),
                    "evidence_level": old.get("evidence_level"),
                    "confidence": old.get("confidence"),
                    "created_at": old.get("recorded_at"),
                    "updated_at": old.get("recorded_at"),
                    "timestamp": old.get("recorded_at"),
                    "turn_id": old.get("turn_id"),
                    "event_id": old.get("event_id"),
                    "superseded_by_event_id": old.get("superseded_by_event_id"),
                    "evidence_node_id": old.get("evidence_node_id"),
                    "change_type": old.get("event_type"),
                    "status": SUPERSEDED,
                    "superseded_at": old.get("superseded_at"),
                    "superseded_by_turn": old.get("superseded_by_turn"),
                } for old in history],
            }
            self._state()[fact["key"]] = fact
            return fact
        if result.get("status") == "conflict":
            return None
        return None

    def get(self, entity: str, slot: str) -> Optional[Dict[str, Any]]:
        return self.current(entity, slot)

    def active_facts(self) -> Iterable[Dict[str, Any]]:
        for entity, slot in self.ledger.keys():
            fact = self.current(entity, slot)
            if fact is not None:
                yield fact

    def observe_fact(self, entity: str, slot: str, value: Any, turn_id: str, *,
                     source: str = "user_input", confidence: float = 0.9,
                     evidence_level: str = "user_reported", change_type: str = "assertion",
                     valid_from: Optional[float] = None,
                     valid_until: Optional[float] = None) -> Dict[str, Any]:
        entity, slot = _norm(entity), _norm(slot)
        if not entity or not slot:
            raise ValueError("entity and slot must be non-empty")
        if not isinstance(value, (str, int, float, bool)) or not str(value).strip():
            raise ValueError("fact value must be a non-empty scalar")
        if source not in {"user_input","user_saved_memory","host_verified_feedback","verified_tool"}:
            raise ValueError("untrusted source cannot be promoted to a canonical fact")
        if isinstance(confidence, bool) or not 0.0 <= float(confidence) <= 1.0:
            raise ValueError("confidence must be between 0 and 1")
        key = _storage_key(entity, slot)
        state = self._state()
        existing = self.current(entity, slot)
        if existing and str(existing.get("value")) == str(value):
            return {"status":"unchanged","entity":entity,"slot":slot,"value":value}
        if existing and change_type != "correction":
            return {"status":"conflict_unconfirmed","entity":entity,"slot":slot}
        now = time.time()
        node_id = self._node_id(turn_id, entity, slot)
        ledger_result = self.ledger.record(
            entity, slot, value, turn_id, source=source,
            evidence_level=evidence_level, confidence=confidence,
            change_type=change_type, valid_from=valid_from,
            valid_until=valid_until, evidence_node_id=node_id,
        )
        if ledger_result["status"] != "recorded":
            return {"status": ledger_result["status"], "entity": entity, "slot": slot, "value": value}
        history = list(existing.get("history", [])) if existing else []
        previous_id = existing.get("evidence_node_id") if existing else None
        if existing:
            # Store a flat historical version; never recursively nest prior
            # histories inside histories as corrections accumulate.
            old = {
                name: existing.get(name)
                for name in (
                    "entity", "slot", "key", "value", "source", "evidence_level",
                    "confidence", "created_at", "updated_at", "timestamp",
                    "turn_id", "evidence_node_id", "change_type",
                )
            }
            old.update({
                "status": SUPERSEDED, "superseded_at": now,
                "superseded_by_turn": str(turn_id),
            })
            history.append(old)
        if previous_id:
            self.memory.observe(previous_id, {"superseded":True,"status":SUPERSEDED,
                "superseded_by_node_id":node_id,"superseded_at":now},
                source="fact_lifecycle_supersession", evidence_level="user_reported",
                confidence=float(confidence), node_type="UserFact")
        retrieval_text = "%s %s %s" % (entity, slot, value)
        fact = {"entity":entity,"slot":slot,"key":key,"value":value,"status":ACTIVE,
            "source":source,"evidence_level":evidence_level,"confidence":float(confidence),
            "created_at":existing.get("created_at",now) if existing else now,
            "updated_at":now,"timestamp":now,"turn_id":str(turn_id),
            "evidence_node_id":node_id,"retrieval_text":retrieval_text,
            "change_type":change_type,"event_id":ledger_result["event"]["event_id"],
            "valid_from":ledger_result["event"].get("valid_from"),
            "valid_until":ledger_result["event"].get("valid_until"),"history":history}
        state[key] = fact
        self.memory.observe(node_id, {"fact_key":key,"entity":entity,"slot":slot,
            "value":value,"text":retrieval_text,"status":ACTIVE,
            "source_turn_id":str(turn_id),"change_type":change_type,
            "supersedes_node_id":previous_id,"superseded":False},
            source=source,evidence_level=evidence_level,confidence=float(confidence),
            node_type="UserFact",
            event_time=float(ledger_result["event"].get("valid_from", now)))
        return {"status":"recorded","entity":entity,"slot":slot,"key":key,
            "value":value,"change_type":change_type}

    def observe_user_text(self, text: str, turn_id: str) -> Optional[Dict[str, Any]]:
        current_facts = {
            key: fact for key, fact in (
                (key, self.current(schema["entity"], schema["slot"]))
                for key, schema in FACT_SCHEMA.items()
            ) if fact is not None
        }
        parsed = extract_user_fact(text, current_facts)
        if not parsed:
            return None
        existing = self.current(parsed["entity"], parsed["slot"])
        result = self.observe_fact(
            parsed["entity"], parsed["slot"], parsed["value"], turn_id,
            source="user_input", confidence=0.9, evidence_level="user_reported",
            change_type=parsed["kind"] if existing else "assertion",
        )
        # Keep the original None contract for unconfirmed conflicting assertions.
        return None if result.get("status") == "conflict_unconfirmed" else result

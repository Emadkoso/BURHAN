"""General provenance-aware canonical fact lifecycle."""
from __future__ import annotations
import hashlib
import re
import time
from typing import Any, Dict, Iterable, Optional, Tuple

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
            if value and len(value) <= 80 and not re.match(r"^(?:ليس|مش|مو|الصحيح|isn't|is not)\b", value, re.I):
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

def extract_user_fact(text: str, current_fact: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    pet = extract_pet_name(text, str(current_fact.get("value")) if current_fact else None)
    if pet:
        return pet
    if not isinstance(text, str):
        return None
    raw = text.strip()
    initial = (
        r"^remember\s+(?:this\s+)?(?:synthetic\s+)?archive\s+code\s*[:=]\s*([A-Za-z0-9][A-Za-z0-9_-]{2,63})\s*[.!?]?$",
        r"^(?:the\s+)?archive\s+code\s+is\s+([A-Za-z0-9][A-Za-z0-9_-]{2,63})\s*[.!?]?$",
    )
    for pattern in initial:
        match = re.match(pattern, raw, re.I)
        if match:
            return {"entity":"archive","slot":"archive_code","key":"archive::archive_code","value":_clean_value(match.group(1)),"kind":"assertion"}
    if current_fact:
        for pattern in (
            r"^(?:correction|correct(?:ion)?|update)\s*[:,-]?\s*(?:the\s+)?archive\s+code\s+is\s+([A-Za-z0-9][A-Za-z0-9_-]{2,63})\s*[.!?]?$",
            r"^(?:the\s+)?correct\s+archive\s+code\s+is\s+([A-Za-z0-9][A-Za-z0-9_-]{2,63})\s*[.!?]?$",
        ):
            match = re.match(pattern, raw, re.I)
            if match and match.group(1) != str(current_fact.get("value")):
                return {"entity":"archive","slot":"archive_code","key":"archive::archive_code","value":_clean_value(match.group(1)),"kind":"correction"}
    return None

def extract_fact_query(query: str) -> Optional[Tuple[str, str]]:
    if not isinstance(query, str):
        return None
    normalized = re.sub(r"[^a-z0-9_\s]", " ", query.lower())
    words = set(normalized.split())
    if "archive" in words:
        for slot in ("code", "identifier", "reference"):
            if slot in words:
                return ("archive", "archive_code")
        for slot in ("password", "date", "location", "owner", "name"):
            if slot in words:
                return ("archive", "archive_" + slot)
    import unicodedata
    lowered = unicodedata.normalize("NFKC", query).lower()
    lowered = "".join(
        char for char in lowered
        if unicodedata.category(char) != "Mn" and char != "\\u0640"
    )
    lowered = re.sub(r"[إأآٱ]", "ا", lowered)
    lowered = lowered.replace("ؤ", "و").replace("ئ", "ي").replace("ى", "ي")
    if any(x in lowered for x in (
        "اسم قطتي", "اسم قطتك", "اسم حيواني الاليف",
        "what is my cat name", "what's my cat name",
        "what is my cat called", "what's my cat called",
        "what is my pet name", "what's my pet name",
        "what is the name of my cat", "what's the name of my cat",
        "what is the name of my pet", "what's the name of my pet",
    )):
        return ("pet", "pet_name")
    return None

class FactLifecycleManager:
    """Canonical entity/slot facts with one ACTIVE version and retained history."""
    STORAGE_KEY = "fact_lifecycle_v1"

    def __init__(self, memory: Any) -> None:
        self.memory = memory

    @staticmethod
    def _node_id(turn_id: str, entity: str = "pet", slot: str = "pet_name") -> str:
        digest = hashlib.sha256(str(turn_id).encode("utf-8")).hexdigest()[:20]
        return "user_fact:%s:%s:%s" % (entity, slot, digest)

    def _state(self) -> Dict[str, Any]:
        state = self.memory.working_memory.setdefault(self.STORAGE_KEY, {})
        return state if isinstance(state, dict) else {}

    def current(self, key: str, slot: Optional[str] = None) -> Optional[Dict[str, Any]]:
        storage_key = key if slot is None else _storage_key(_norm(key), _norm(slot))
        fact = self._state().get(storage_key)
        if not isinstance(fact, dict) or fact.get("status", ACTIVE) != ACTIVE:
            return None
        return dict(fact)

    def get(self, entity: str, slot: str) -> Optional[Dict[str, Any]]:
        return self.current(entity, slot)

    def active_facts(self) -> Iterable[Dict[str, Any]]:
        for fact in self._state().values():
            if isinstance(fact, dict) and fact.get("status", ACTIVE) == ACTIVE:
                yield dict(fact)

    def observe_fact(self, entity: str, slot: str, value: Any, turn_id: str, *,
                     source: str = "user_input", confidence: float = 0.9,
                     evidence_level: str = "user_reported", change_type: str = "assertion") -> Dict[str, Any]:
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
        existing = state.get(key)
        if not isinstance(existing, dict) or existing.get("status", ACTIVE) != ACTIVE:
            existing = None
        if existing and str(existing.get("value")) == str(value):
            return {"status":"unchanged","entity":entity,"slot":slot,"value":value}
        if existing and change_type != "correction":
            return {"status":"conflict_unconfirmed","entity":entity,"slot":slot}
        now = time.time()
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
        node_id = self._node_id(turn_id, entity, slot)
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
            "change_type":change_type,"history":history[-100:]}
        state[key] = fact
        self.memory.observe(node_id, {"fact_key":key,"entity":entity,"slot":slot,
            "value":value,"text":retrieval_text,"status":ACTIVE,
            "source_turn_id":str(turn_id),"change_type":change_type,
            "supersedes_node_id":previous_id,"superseded":False},
            source=source,evidence_level=evidence_level,confidence=float(confidence),
            node_type="UserFact")
        return {"status":"recorded","entity":entity,"slot":slot,"key":key,
            "value":value,"change_type":change_type}

    def observe_user_text(self, text: str, turn_id: str) -> Optional[Dict[str, Any]]:
        pet = self.current("pet_name")
        archive = self.current("archive","archive_code")
        parsed = extract_user_fact(text, pet or archive)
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

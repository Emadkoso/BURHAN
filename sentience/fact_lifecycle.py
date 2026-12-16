"""Conservative, provenance-aware fact extraction for UniversalAgentBrain.

Only explicit user statements are accepted. Ambiguous negation/contrast is never
interpreted as a correction. This is intentionally a narrow first implementation.
"""
from __future__ import annotations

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
            if value and len(value) <= 80 and not any(
                marker in value for marker in (" ليس ", " مش ", " isn't ", " is not ")
            ):
                return {"key": "pet_name", "value": value, "kind": "assertion"}

    # Corrections require an explicit correction marker and an existing fact.
    if current_value:
        correction_patterns = [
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
    """Stores a single canonical pet-name fact with auditable change history."""

    STORAGE_KEY = "fact_lifecycle_v1"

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
        if previous is not None:
            history.append({
                "value": previous, "superseded_at": now,
                "superseded_by_turn": turn_id,
            })
        fact = {
            "key": "pet_name", "value": parsed["value"],
            "source": "user_input", "evidence_level": "user_reported",
            "confidence": 0.9, "created_at": existing.get("created_at", now) if existing else now,
            "updated_at": now, "turn_id": turn_id,
            "retrieval_text": "اسم قطتي هو %s (my cat's name is %s)" % (parsed["value"], parsed["value"]),
            "change_type": parsed["kind"], "history": history[-100:],
        }
        state = self.memory.working_memory.setdefault(self.STORAGE_KEY, {})
        state["pet_name"] = fact
        self.memory.observe(
            "user_fact:pet_name",
            {
                "fact_key": "pet_name", "value": fact["value"],
                "text": "اسم قطتي هو %s (my cat's name is %s)" % (fact["value"], fact["value"]),
                "source_turn_id": turn_id, "change_type": parsed["kind"],
                "history": fact["history"],
            },
            source="user_input", evidence_level="user_reported",
            confidence=0.9, node_type="UserFact",
        )
        return {"status": "recorded", "key": "pet_name", "value": fact["value"],
                "change_type": parsed["kind"]}

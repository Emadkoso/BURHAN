"""Bounded bitemporal fact ledger backed by TII durable snapshot state.

The ledger separates valid time (when a fact applies) from transaction time
(when BURHAN recorded it). Events are append-only; current state is a projection.
"""
from __future__ import annotations

import hashlib
import json
import math
import time
from typing import Any, Dict, Iterable, List, Optional, Tuple


_ALLOWED_SOURCES = {
    "user_input", "user_saved_memory", "host_verified_feedback", "verified_tool"
}


def _key(entity: str, slot: str) -> str:
    return "pet_name" if entity == "pet" and slot == "pet_name" else "%s::%s" % (entity, slot)


def _finite_time(value: Any, name: str) -> float:
    if isinstance(value, bool):
        raise TypeError("%s must be a finite timestamp" % name)
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("%s must be a finite timestamp" % name) from exc
    if not math.isfinite(result) or result < 0:
        raise ValueError("%s must be a non-negative finite timestamp" % name)
    return result


class TemporalKnowledgeLedger:
    """Append-only, bounded fact history with valid-time and recorded-time queries.

    Corrections supersede an earlier event from an explicit effective time.
    An earlier knowledge-time query therefore still returns what was known then.
    The ledger is stored outside episode working memory and survives reset_episode().
    """

    def __init__(self, memory: Any) -> None:
        if not callable(getattr(memory, "append_fact_event", None)):
            raise TypeError("memory must expose append_fact_event()")
        ledger = getattr(memory, "fact_ledger", None)
        if ledger is None or not hasattr(ledger, "__iter__"):
            raise TypeError("memory must expose a durable fact_ledger")
        self.memory = memory

    def _events(self, entity: str, slot: str,
                known_at: Optional[float] = None,
                known_sequence: Optional[int] = None) -> List[Dict[str, Any]]:
        cutoff = _finite_time(known_at, "known_at") if known_at is not None else float("inf")
        if known_sequence is not None and (
            isinstance(known_sequence, bool) or not isinstance(known_sequence, int)
            or known_sequence < 0
        ):
            raise ValueError("known_sequence must be a non-negative integer")
        key = _key(entity, slot)
        return [
            dict(event) for event in self.memory.fact_ledger
            if event.get("fact_key") == key
            and isinstance(event.get("recorded_at"), (int, float))
            and float(event["recorded_at"]) <= cutoff
            and (
                known_sequence is None
                or int(event.get("recorded_sequence", 0)) <= known_sequence
            )
            and event.get("event_type") in {"assertion", "correction"}
        ]

    def history(self, entity: str, slot: str, *,
                known_at: Optional[float] = None,
                known_sequence: Optional[int] = None) -> List[Dict[str, Any]]:
        events = self._events(entity, slot, known_at, known_sequence)
        return sorted(events, key=lambda item: (
            float(item.get("valid_from", item.get("recorded_at", 0.0))),
            float(item.get("recorded_at", 0.0)),
            int(item.get("recorded_sequence", 0)),
            str(item.get("event_id", "")),
        ))

    def query(self, entity: str, slot: str, *,
              as_of: Optional[float] = None,
              known_at: Optional[float] = None,
              known_sequence: Optional[int] = None) -> Dict[str, Any]:
        valid_time = _finite_time(as_of, "as_of") if as_of is not None else time.time()
        events = self.history(
            entity, slot, known_at=known_at, known_sequence=known_sequence
        )
        superseded_by: Dict[str, Dict[str, Any]] = {}
        for event in events:
            previous_id = event.get("supersedes_event_id")
            if previous_id:
                previous = superseded_by.get(str(previous_id))
                if previous is None or float(event["valid_from"]) < float(previous["valid_from"]):
                    superseded_by[str(previous_id)] = event

        applicable = []
        for event in events:
            start = _finite_time(event.get("valid_from", event["recorded_at"]), "valid_from")
            explicit_end = event.get("valid_until")
            end = _finite_time(explicit_end, "valid_until") if explicit_end is not None else float("inf")
            correction = superseded_by.get(str(event["event_id"]))
            if correction is not None:
                end = min(end, _finite_time(correction["valid_from"], "correction.valid_from"))
            if start <= valid_time < end:
                applicable.append(event)

        if len(applicable) > 1:
            return {
                "status": "conflict", "entity": entity, "slot": slot,
                "facts": applicable, "as_of": valid_time, "known_at": known_at,
                "known_sequence": known_sequence,
                "history_may_be_truncated": self.memory.fact_ledger_dropped > 0,
            }
        if not applicable:
            return {
                "status": "unknown", "entity": entity, "slot": slot,
                "fact": None, "as_of": valid_time, "known_at": known_at,
                "known_sequence": known_sequence,
                "history_may_be_truncated": self.memory.fact_ledger_dropped > 0,
            }
        selected = applicable[0]
        superseded_history = []
        for event in events:
            if event["event_id"] == selected["event_id"]:
                continue
            correction = superseded_by.get(str(event["event_id"]))
            if correction is not None:
                superseded_history.append({
                    **event,
                    "status": "SUPERSEDED",
                    "superseded_at": correction["recorded_at"],
                    "superseded_by_turn": correction.get("turn_id"),
                    "superseded_by_event_id": correction["event_id"],
                })
        superseded_history.sort(key=lambda item: (
            float(item.get("recorded_at", 0.0)), str(item.get("event_id", ""))
        ))
        return {
            "status": "found", "entity": entity, "slot": slot,
            "fact": dict(selected), "history": superseded_history,
            "as_of": valid_time, "known_at": known_at, "known_sequence": known_sequence,
            "history_may_be_truncated": self.memory.fact_ledger_dropped > 0,
        }

    def current(self, entity: str, slot: str) -> Optional[Dict[str, Any]]:
        result = self.query(entity, slot)
        if result["status"] == "found":
            return dict(result["fact"])
        return None

    def record(self, entity: str, slot: str, value: Any, turn_id: str, *,
               source: str, evidence_level: str, confidence: float,
               change_type: str = "assertion",
               valid_from: Optional[float] = None,
               valid_until: Optional[float] = None,
               evidence_node_id: Optional[str] = None) -> Dict[str, Any]:
        if not isinstance(entity, str) or not entity.strip() or len(entity.strip()) > 128:
            raise ValueError("entity must be non-empty text up to 128 characters")
        if not isinstance(slot, str) or not slot.strip() or len(slot.strip()) > 128:
            raise ValueError("slot must be non-empty text up to 128 characters")
        if not isinstance(turn_id, str) or not turn_id.strip() or len(turn_id) > 256:
            raise ValueError("turn_id must be non-empty text up to 256 characters")
        if not isinstance(value, (str, int, float, bool)) or not str(value).strip():
            raise ValueError("fact value must be a non-empty scalar")
        if isinstance(value, float) and not math.isfinite(value):
            raise ValueError("numeric fact values must be finite")
        if len(str(value)) > 4096:
            raise ValueError("fact value exceeds 4096 characters")
        if source not in _ALLOWED_SOURCES:
            raise ValueError("untrusted source cannot be promoted to a canonical fact")
        if isinstance(confidence, bool):
            raise TypeError("confidence must be numeric")
        try:
            score = float(confidence)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("confidence must be between 0 and 1") from exc
        if not math.isfinite(score) or not 0.0 <= score <= 1.0:
            raise ValueError("confidence must be between 0 and 1")
        if change_type not in {"assertion", "correction"}:
            raise ValueError("change_type must be assertion or correction")

        entity, slot = entity.strip(), slot.strip()
        recorded_at = time.time()
        start = _finite_time(valid_from, "valid_from") if valid_from is not None else recorded_at
        end = _finite_time(valid_until, "valid_until") if valid_until is not None else None
        if end is not None and end <= start:
            raise ValueError("valid_until must be later than valid_from")
        if start > recorded_at:
            raise ValueError("valid_from cannot be later than recorded_at")

        existing = self.current(entity, slot)
        if existing and str(existing.get("value")) == str(value):
            return {"status": "unchanged", "event": existing}
        if existing and change_type != "correction":
            return {"status": "conflict_unconfirmed", "entity": entity, "slot": slot}
        if change_type == "correction" and existing is None:
            return {"status": "conflict_unconfirmed", "entity": entity, "slot": slot}

        payload = {
            "event_type": change_type,
            "entity": entity,
            "slot": slot,
            "fact_key": _key(entity, slot),
            "value": value,
            "source": source,
            "evidence_level": evidence_level,
            "confidence": score,
            "turn_id": turn_id,
            "recorded_at": recorded_at,
            "valid_from": start,
            "valid_until": end,
            "supersedes_event_id": existing.get("event_id") if existing else None,
            "evidence_node_id": evidence_node_id,
        }
        identity = json.dumps(
            [payload["event_type"], payload["fact_key"], turn_id, value, start],
            ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str,
        )
        payload["event_id"] = "fact-event:" + hashlib.sha256(identity.encode("utf-8")).hexdigest()
        stored = self.memory.append_fact_event(payload)
        return {"status": "recorded", "event": stored}

    def keys(self) -> Iterable[Tuple[str, str]]:
        found = set()
        for event in self.memory.fact_ledger:
            entity, slot = event.get("entity"), event.get("slot")
            if isinstance(entity, str) and isinstance(slot, str):
                found.add((entity, slot))
        return tuple(sorted(found))


__all__ = ["TemporalKnowledgeLedger"]

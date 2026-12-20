"""Persistent canonical entity identity with explicit, auditable resolution.

Frame-local mentions are never auto-merged by spelling or embedding similarity.
A trusted host must explicitly create, link, or merge identities.
"""
from __future__ import annotations

import hashlib
import json
import time
import uuid
from typing import Any, Dict, Iterable, List, Mapping, Optional


MAX_SEMANTIC_FRAME_LEDGER_BYTES = 8 * 1024 * 1024


def _text(value: Any, name: str, limit: int = 512) -> str:
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
        raise ValueError("%s must be non-empty text up to %d characters" % (name, limit))
    return value.strip()


def _json_size(value: Any, limit: int = 65536) -> None:
    try:
        encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("identity payload must be finite JSON data") from exc
    if len(encoded.encode("utf-8")) > limit:
        raise ValueError("identity payload exceeds size limit")


class EntityIdentityLedger:
    """Durable identity registry attached to a TIIEngine snapshot.

    Identity resolution is an explicit host decision. Similar labels are only
    candidates and are never treated as proof that two mentions are identical.
    """

    def __init__(self, memory: Any) -> None:
        if not callable(getattr(memory, "save", None)) or not hasattr(memory, "memory_limit"):
            raise TypeError("memory must be a TIIEngine-compatible durable store")
        if not hasattr(memory, "entity_identity_state"):
            memory.entity_identity_state = {
                "entities": {}, "mentions": {}, "redirects": {},
            }
        if not hasattr(memory, "entity_identity_events"):
            from collections import deque
            memory.entity_identity_events = deque(maxlen=memory.memory_limit)
        if not hasattr(memory, "entity_identity_event_dropped"):
            memory.entity_identity_event_dropped = 0
        if not hasattr(memory, "semantic_frame_ledger"):
            from collections import deque
            memory.semantic_frame_ledger = deque(maxlen=memory.memory_limit)
        if not hasattr(memory, "semantic_frame_event_dropped"):
            memory.semantic_frame_event_dropped = 0
        if not hasattr(memory, "semantic_frame_ledger_bytes"):
            memory.semantic_frame_ledger_bytes = sum(
                len(json.dumps(item, ensure_ascii=False, sort_keys=True, allow_nan=False).encode("utf-8"))
                for item in memory.semantic_frame_ledger
            )
        self.memory = memory

    @property
    def state(self) -> Dict[str, Any]:
        return self.memory.entity_identity_state

    def _event(self, event_type: str, payload: Dict[str, Any], actor: str) -> Dict[str, Any]:
        event = {
            "event_id": "identity-event:" + uuid.uuid4().hex,
            "event_type": event_type,
            "actor": _text(actor, "actor", 128),
            "payload": dict(payload),
            "recorded_at": time.time(),
            "recorded_tick": self.memory.current_tick,
            "recorded_sequence": self.memory.next_sequence(),
        }
        _json_size(event, 4096)
        events = self.memory.entity_identity_events
        if len(events) >= self.memory.memory_limit:
            self.memory.entity_identity_event_dropped += 1
        events.append(event)
        return event

    @staticmethod
    def _mention_id(frame_id: str, local_entity_id: str) -> str:
        raw = (frame_id + chr(0) + local_entity_id).encode("utf-8")
        return "mention:" + hashlib.sha256(raw).hexdigest()

    def record_frame(self, frame: Mapping[str, Any], frame_id: str,
                     turn_id: str) -> Dict[str, Any]:
        if not isinstance(frame, Mapping):
            raise TypeError("frame must be a mapping")
        frame_id = _text(frame_id, "frame_id", 256)
        turn_id = _text(turn_id, "turn_id", 256)
        # Normalize at the persistence boundary. SemanticFrame.to_dict()
        # legitimately contains tuples (entities, relations, scripts), while
        # JSON snapshots restore them as lists. Canonical JSON-native data keeps
        # first-write and post-restart idempotency comparisons equivalent.
        try:
            payload = json.loads(json.dumps(
                dict(frame), ensure_ascii=False, sort_keys=True, allow_nan=False
            ))
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("semantic frame must contain finite JSON-compatible data") from exc
        _json_size(payload, 65536)
        existing = next(
            (item for item in self.memory.semantic_frame_ledger
             if item.get("frame_id") == frame_id), None,
        )
        if existing is not None:
            if existing.get("frame") != payload:
                raise ValueError("frame_id collision with different semantic content")
            return {
                "frame_id": frame_id,
                "mention_ids": list(existing.get("mention_ids", [])),
                "idempotent": True,
            }
        entities = payload.get("entities", [])
        if not isinstance(entities, list):
            raise ValueError("frame entities must be a list")
        frame_digest = hashlib.sha256(json.dumps(
            payload, ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False,
        ).encode("utf-8")).hexdigest()
        normalized_entities = []
        local_ids = set()
        for entity in entities:
            if not isinstance(entity, Mapping):
                raise ValueError("frame entity must be an object")
            local_id = _text(entity.get("entity_id"), "entity.entity_id", 128)
            if local_id in local_ids:
                raise ValueError("frame entity IDs must be unique")
            local_ids.add(local_id)
            label = _text(entity.get("label"), "entity.label", 512)
            entity_type = _text(entity.get("entity_type", "unknown"), "entity_type", 128)
            normalized_entities.append((local_id, label, entity_type))
        new_mention_count = sum(
            1 for local_id, _, _ in normalized_entities
            if self._mention_id(frame_id, local_id) not in self.state["mentions"]
        )
        if len(self.state["mentions"]) + new_mention_count > self.memory.memory_limit:
            raise RuntimeError("canonical identity mention capacity reached")
        mention_ids = []
        all_mentions_existing = bool(normalized_entities)
        for local_id, label, entity_type in normalized_entities:
            mention_id = self._mention_id(frame_id, local_id)
            mention = {
                "mention_id": mention_id, "frame_id": frame_id,
                "turn_id": turn_id, "local_entity_id": local_id,
                "label": label, "entity_type": entity_type,
                "frame_digest": frame_digest,
                "canonical_entity_id": None, "recorded_at": time.time(),
            }
            prior = self.state["mentions"].get(mention_id)
            if prior is not None:
                stable_keys = (
                    "mention_id", "frame_id", "turn_id", "local_entity_id",
                    "label", "entity_type", "frame_digest",
                )
                if any(prior.get(key) != mention.get(key) for key in stable_keys):
                    raise ValueError("mention identity collision")
            else:
                all_mentions_existing = False
                self.state["mentions"][mention_id] = mention
                self._event("mention_observed", mention, actor="semantic_frame_ingestor")
            mention_ids.append(mention_id)
        record = {
            "frame_id": frame_id, "turn_id": turn_id,
            "recorded_at": time.time(), "recorded_tick": self.memory.current_tick,
            "recorded_sequence": self.memory.next_sequence(),
            "frame": payload, "mention_ids": mention_ids,
        }
        frames = self.memory.semantic_frame_ledger
        record_size = len(json.dumps(
            record, ensure_ascii=False, sort_keys=True, allow_nan=False
        ).encode("utf-8"))
        if record_size > MAX_SEMANTIC_FRAME_LEDGER_BYTES:
            raise ValueError("semantic frame exceeds ledger byte budget")
        if len(frames) >= self.memory.memory_limit:
            removed = frames.popleft()
            self.memory.semantic_frame_ledger_bytes -= len(json.dumps(
                removed, ensure_ascii=False, sort_keys=True, allow_nan=False
            ).encode("utf-8"))
            self.memory.semantic_frame_event_dropped += 1
        frames.append(record)
        self.memory.semantic_frame_ledger_bytes += record_size
        while frames and self.memory.semantic_frame_ledger_bytes > MAX_SEMANTIC_FRAME_LEDGER_BYTES:
            removed = frames.popleft()
            self.memory.semantic_frame_ledger_bytes -= len(json.dumps(
                removed, ensure_ascii=False, sort_keys=True, allow_nan=False
            ).encode("utf-8"))
            self.memory.semantic_frame_event_dropped += 1
        return {
            "frame_id": frame_id, "mention_ids": mention_ids,
            "idempotent": all_mentions_existing,
        }

    def register_entity(self, label: str, entity_type: str = "unknown", *,
                        actor: str, evidence_refs: Optional[Iterable[str]] = None,
                        entity_id: Optional[str] = None) -> Dict[str, Any]:
        label = _text(label, "label", 512)
        entity_type = _text(entity_type, "entity_type", 128)
        actor = _text(actor, "actor", 128)
        identity = _text(entity_id, "entity_id", 128) if entity_id else "entity:" + uuid.uuid4().hex
        refs = list(evidence_refs or [])
        if len(refs) > 8 or any(not isinstance(x, str) or not x.strip() or len(x) > 256 for x in refs):
            raise ValueError("evidence_refs must contain at most 8 non-empty IDs")
        if identity in self.state["entities"] or identity in self.state["redirects"]:
            raise ValueError("entity_id already exists")
        if len(self.state["entities"]) >= self.memory.memory_limit:
            raise RuntimeError("canonical entity capacity reached")
        entity = {
            "entity_id": identity, "label": label, "entity_type": entity_type,
            "aliases": [label], "status": "active", "merged_into": None,
            "created_at": time.time(), "created_by": actor,
            "evidence_refs": refs,
        }
        _json_size(entity)
        self.state["entities"][identity] = entity
        self._event("entity_registered", entity, actor)
        return dict(entity)

    def _canonical_id(self, entity_id: str) -> str:
        current = _text(entity_id, "entity_id", 128)
        seen = set()
        while current in self.state["redirects"]:
            if current in seen:
                raise ValueError("identity redirect cycle detected")
            seen.add(current)
            current = self.state["redirects"][current]
        return current

    def link_mention(self, mention_id: str, entity_id: str, *,
                     actor: str, evidence_refs: Optional[Iterable[str]] = None) -> Dict[str, Any]:
        mention_id = _text(mention_id, "mention_id", 256)
        entity_id = self._canonical_id(entity_id)
        actor = _text(actor, "actor", 128)
        mention = self.state["mentions"].get(mention_id)
        entity = self.state["entities"].get(entity_id)
        if mention is None or entity is None or entity.get("status") != "active":
            raise ValueError("mention or active canonical entity does not exist")
        if mention["entity_type"] != "unknown" and entity["entity_type"] != "unknown" and mention["entity_type"] != entity["entity_type"]:
            raise ValueError("entity type mismatch; identity link rejected")
        prior = mention.get("canonical_entity_id")
        if prior is not None:
            prior_canonical = self._canonical_id(prior)
            if prior_canonical != entity_id:
                raise ValueError("mention is already linked to a different identity")
            return {
                "mention_id": mention_id,
                "canonical_entity_id": entity_id,
                "status": "already_linked",
            }
        # Homonyms are valid: duplicate labels may refer to different real entities.
        # The caller selected an exact canonical ID, so never resolve by alias here.
        alias = mention["label"]
        refs = list(evidence_refs or [])
        if len(refs) > 8 or any(not isinstance(x, str) or not x.strip() or len(x) > 256 for x in refs):
            raise ValueError("evidence_refs must contain at most 8 non-empty IDs")
        mention["canonical_entity_id"] = entity_id
        if alias.casefold() not in {value.casefold() for value in entity["aliases"]}:
            entity["aliases"].append(alias)
        event = self._event("mention_linked", {
            "mention_id": mention_id, "entity_id": entity_id,
            "evidence_refs": refs,
        }, actor)
        return {"mention_id": mention_id, "canonical_entity_id": entity_id, "event_id": event["event_id"]}

    def merge_entities(self, source_id: str, target_id: str, *,
                       actor: str, evidence_refs: Optional[Iterable[str]] = None) -> Dict[str, Any]:
        source_id = self._canonical_id(source_id)
        target_id = self._canonical_id(target_id)
        actor = _text(actor, "actor", 128)
        if source_id == target_id:
            raise ValueError("cannot merge an entity into itself")
        source = self.state["entities"].get(source_id)
        target = self.state["entities"].get(target_id)
        if source is None or target is None or source.get("status") != "active" or target.get("status") != "active":
            raise ValueError("both entities must be active")
        if source["entity_type"] != "unknown" and target["entity_type"] != "unknown" and source["entity_type"] != target["entity_type"]:
            raise ValueError("entity type mismatch; merge rejected")
        refs = list(evidence_refs or [])
        if len(refs) > 8 or any(not isinstance(x, str) or not x.strip() or len(x) > 256 for x in refs):
            raise ValueError("evidence_refs must contain at most 8 non-empty IDs")
        aliases = {value.casefold() for value in target["aliases"]}
        for alias in source["aliases"]:
            if alias.casefold() not in aliases:
                target["aliases"].append(alias)
                aliases.add(alias.casefold())
        source["status"] = "merged"
        source["merged_into"] = target_id
        self.state["redirects"][source_id] = target_id
        for mention in self.state["mentions"].values():
            if mention.get("canonical_entity_id") == source_id:
                mention["canonical_entity_id"] = target_id
        event = self._event("entities_merged", {
            "source_id": source_id, "target_id": target_id,
            "evidence_refs": refs,
        }, actor)
        return {"source_id": source_id, "canonical_entity_id": target_id, "event_id": event["event_id"]}

    def split_mention(self, mention_id: str, *, actor: str,
                      evidence_refs: Optional[Iterable[str]] = None) -> Dict[str, Any]:
        """Separate one previously linked mention into a new canonical identity."""
        mention_id = _text(mention_id, "mention_id", 256)
        actor = _text(actor, "actor", 128)
        mention = self.state["mentions"].get(mention_id)
        if mention is None or mention.get("canonical_entity_id") is None:
            raise ValueError("only a resolved mention can be split")
        old_id = self._canonical_id(mention["canonical_entity_id"])
        refs = list(evidence_refs or [])
        if len(refs) > 8 or any(not isinstance(x, str) or not x.strip() or len(x) > 256 for x in refs):
            raise ValueError("evidence_refs must contain at most 8 non-empty IDs")
        if len(self.state["entities"]) >= self.memory.memory_limit:
            raise RuntimeError("canonical entity capacity reached")
        new_id = "entity:" + uuid.uuid4().hex
        new_entity = {
            "entity_id": new_id, "label": mention["label"],
            "entity_type": mention["entity_type"], "aliases": [mention["label"]],
            "status": "active", "merged_into": None, "created_at": time.time(),
            "created_by": actor, "evidence_refs": refs,
        }
        self.state["entities"][new_id] = new_entity
        mention["canonical_entity_id"] = new_id
        event = self._event("mention_split", {
            "mention_id": mention_id, "previous_entity_id": old_id,
            "new_entity_id": new_id, "evidence_refs": refs,
        }, actor)
        return {"mention_id": mention_id, "previous_entity_id": old_id,
                "canonical_entity_id": new_id, "event_id": event["event_id"]}

    def resolve_mention(self, mention_id: str) -> Dict[str, Any]:
        mention_id = _text(mention_id, "mention_id", 256)
        mention = self.state["mentions"].get(mention_id)
        if mention is None:
            return {"status": "not_found", "canonical_entity_id": None}
        canonical = mention.get("canonical_entity_id")
        if canonical is None:
            return {"status": "unresolved", "canonical_entity_id": None,
                    "label": mention["label"], "entity_type": mention["entity_type"]}
        canonical = self._canonical_id(canonical)
        return {"status": "resolved", "canonical_entity_id": canonical,
                "entity": dict(self.state["entities"][canonical])}

    def find_candidates(self, label: str, entity_type: str = "unknown") -> List[Dict[str, Any]]:
        """Return exact-label candidates for host review; never links automatically."""
        label = _text(label, "label", 512).casefold()
        entity_type = _text(entity_type, "entity_type", 128)
        return [
            dict(entity) for entity in self.state["entities"].values()
            if entity.get("status") == "active"
            and (entity_type == "unknown" or entity["entity_type"] in {entity_type, "unknown"})
            and any(str(alias).casefold() == label for alias in entity.get("aliases", []))
        ]


__all__ = ["EntityIdentityLedger"]

"""Immutable world-model snapshots; associations are never causal by default."""
from dataclasses import dataclass
from typing import Tuple

from burhan.cei.causal_model import CausalLink


WORLD_RELATION_TYPES = (
    "ASSOCIATION", "TEMPORAL", "CONSTRAINT", "COMPOSITION", "DEPENDENCY",
)


@dataclass(frozen=True)
class WorldEntity:
    entity_id: str
    entity_type: str
    label: str
    attributes: Tuple[Tuple[str, str], ...] = ()
    knowledge_refs: Tuple[str, ...] = ()

    def __post_init__(self):
        for name in ("entity_id", "entity_type", "label"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(name + " must be a non-empty string")
        if not isinstance(self.attributes, tuple):
            raise TypeError("attributes must be a tuple of (key, value) pairs")
        seen = set()
        for item in self.attributes:
            if not isinstance(item, tuple) or len(item) != 2:
                raise TypeError("each attribute must be a 2-item tuple")
            key, value = item
            if not isinstance(key, str) or not key.strip():
                raise ValueError("attribute keys must be non-empty strings")
            if not isinstance(value, str):
                raise TypeError("attribute values must be strings")
            if key in seen:
                raise ValueError("attribute keys must be unique")
            seen.add(key)
        _validate_refs("knowledge_refs", self.knowledge_refs)


@dataclass(frozen=True)
class WorldRelation:
    relation_id: str
    source_entity_id: str
    target_entity_id: str
    relation_type: str
    evidence_refs: Tuple[str, ...] = ()
    scope: str = ""

    def __post_init__(self):
        for name in ("relation_id", "source_entity_id", "target_entity_id"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(name + " must be a non-empty string")
        if self.source_entity_id == self.target_entity_id:
            raise ValueError("self-relations are not supported")
        if self.relation_type not in WORLD_RELATION_TYPES:
            raise ValueError("unsupported relation_type; causal links use CausalLink")
        _validate_refs("evidence_refs", self.evidence_refs)
        if not isinstance(self.scope, str):
            raise TypeError("scope must be a string")


@dataclass(frozen=True)
class WorldModelSnapshot:
    snapshot_id: str
    entities: Tuple[WorldEntity, ...] = ()
    relations: Tuple[WorldRelation, ...] = ()
    causal_links: Tuple[CausalLink, ...] = ()
    as_of: str = ""

    def __post_init__(self):
        if not isinstance(self.snapshot_id, str) or not self.snapshot_id.strip():
            raise ValueError("snapshot_id is required")
        if not isinstance(self.entities, tuple) or not isinstance(self.relations, tuple):
            raise TypeError("entities and relations must be tuples")
        if not isinstance(self.causal_links, tuple):
            raise TypeError("causal_links must be a tuple")
        if any(not isinstance(item, WorldEntity) for item in self.entities):
            raise TypeError("entities must contain WorldEntity values")
        if any(not isinstance(item, WorldRelation) for item in self.relations):
            raise TypeError("relations must contain WorldRelation values")
        if any(not isinstance(item, CausalLink) for item in self.causal_links):
            raise TypeError("causal_links must contain CausalLink values")
        entity_ids = [item.entity_id for item in self.entities]
        if len(entity_ids) != len(set(entity_ids)):
            raise ValueError("entity IDs must be unique")
        relation_ids = [item.relation_id for item in self.relations]
        if len(relation_ids) != len(set(relation_ids)):
            raise ValueError("relation IDs must be unique")
        known = set(entity_ids)
        for relation in self.relations:
            if relation.source_entity_id not in known or relation.target_entity_id not in known:
                raise ValueError("relation endpoint is absent from this snapshot")
        causal_ids = [item.link_id for item in self.causal_links]
        for link in self.causal_links:
            if link.cause_entity_id not in known or link.effect_entity_id not in known:
                raise ValueError("causal link endpoint is absent from this snapshot")
        if len(causal_ids) != len(set(causal_ids)):
            raise ValueError("causal link IDs must be unique")
        if not isinstance(self.as_of, str):
            raise TypeError("as_of must be a string")


def _validate_refs(name, values):
    if not isinstance(values, tuple):
        raise TypeError(name + " must be a tuple")
    if any(not isinstance(item, str) or not item.strip() for item in values):
        raise ValueError(name + " entries must be non-empty strings")
    if len(values) != len(set(values)):
        raise ValueError(name + " entries must be unique")

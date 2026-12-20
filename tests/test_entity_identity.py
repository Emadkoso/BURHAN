import json

import pytest

from burhan.entity_identity import EntityIdentityLedger
from burhan.tii import TIIEngine


def _frame(label="Mishmish", entity_type="animal", local_id="pet"):
    return {
        "text": "My cat is called " + label,
        "language_tag": "en",
        "scripts": ["Latin"],
        "entities": [{
            "entity_id": local_id,
            "label": label,
            "entity_type": entity_type,
        }],
        "relations": [],
        "status": "parsed",
        "confidence": 0.9,
    }


def test_frame_mentions_are_persisted_and_survive_episode_reset():
    memory = TIIEngine(ticks_per_game_day=24)
    ledger = EntityIdentityLedger(memory)
    observed = ledger.record_frame(_frame(), "frame:1", "turn:1")
    mention_id = observed["mention_ids"][0]

    memory.reset_episode()
    restored = TIIEngine.from_dict(json.loads(json.dumps(memory.to_dict())))
    restored_ledger = EntityIdentityLedger(restored)

    assert restored_ledger.resolve_mention(mention_id)["status"] == "unresolved"
    assert len(restored.semantic_frame_ledger) == 1
    assert len(restored.entity_identity_events) == 1


def test_same_label_is_only_a_candidate_and_never_auto_links():
    memory = TIIEngine(ticks_per_game_day=24)
    ledger = EntityIdentityLedger(memory)
    entity = ledger.register_entity("Mishmish", "animal", actor="host")
    first = ledger.record_frame(_frame(), "frame:1", "turn:1")
    second = ledger.record_frame(_frame(), "frame:2", "turn:2")

    assert ledger.find_candidates("Mishmish", "animal")[0]["entity_id"] == entity["entity_id"]
    assert ledger.resolve_mention(first["mention_ids"][0])["status"] == "unresolved"
    assert ledger.resolve_mention(second["mention_ids"][0])["status"] == "unresolved"

    ledger.link_mention(first["mention_ids"][0], entity["entity_id"], actor="host",
                        evidence_refs=["user-confirmation:1"])
    ledger.link_mention(second["mention_ids"][0], entity["entity_id"], actor="host",
                        evidence_refs=["user-confirmation:2"])
    repeated = ledger.link_mention(
        second["mention_ids"][0], entity["entity_id"], actor="host"
    )
    assert repeated["status"] == "already_linked"
    assert ledger.resolve_mention(second["mention_ids"][0])["canonical_entity_id"] == entity["entity_id"]


def test_identity_link_rejects_entity_type_mismatch():
    memory = TIIEngine(ticks_per_game_day=24)
    ledger = EntityIdentityLedger(memory)
    entity = ledger.register_entity("Mishmish", "animal", actor="host")
    mention = ledger.record_frame(_frame("Mishmish", "person"), "frame:1", "turn:1")

    with pytest.raises(ValueError, match="type mismatch"):
        ledger.link_mention(mention["mention_ids"][0], entity["entity_id"], actor="host")


def test_merge_is_explicit_and_redirects_prior_mentions():
    memory = TIIEngine(ticks_per_game_day=24)
    ledger = EntityIdentityLedger(memory)
    first = ledger.register_entity("Mishmish", "animal", actor="host")
    second = ledger.register_entity("Mish", "animal", actor="host")
    mention = ledger.record_frame(_frame("Mish", "animal"), "frame:1", "turn:1")
    ledger.link_mention(mention["mention_ids"][0], second["entity_id"], actor="host")
    
    result = ledger.merge_entities(
        second["entity_id"], first["entity_id"], actor="host",
        evidence_refs=["manual-review:merge-1"],
    )

    assert result["canonical_entity_id"] == first["entity_id"]
    assert ledger.resolve_mention(mention["mention_ids"][0])["canonical_entity_id"] == first["entity_id"]
    assert ledger.state["entities"][second["entity_id"]]["status"] == "merged"


def test_identity_merge_rejects_type_mismatch_and_self_merge():
    memory = TIIEngine(ticks_per_game_day=24)
    ledger = EntityIdentityLedger(memory)
    animal = ledger.register_entity("Mishmish", "animal", actor="host")
    person = ledger.register_entity("Sam", "person", actor="host")

    with pytest.raises(ValueError, match="type mismatch"):
        ledger.merge_entities(animal["entity_id"], person["entity_id"], actor="host")
    with pytest.raises(ValueError, match="itself"):
        ledger.merge_entities(animal["entity_id"], animal["entity_id"], actor="host")


def test_frame_ingestion_is_idempotent_and_rejects_frame_id_collision():
    memory = TIIEngine(ticks_per_game_day=24)
    ledger = EntityIdentityLedger(memory)
    first = ledger.record_frame(_frame(), "frame:stable", "turn:1")
    again = ledger.record_frame(_frame(), "frame:stable", "turn:1")

    assert first["mention_ids"] == again["mention_ids"]
    assert again["idempotent"] is True
    with pytest.raises(ValueError, match="collision"):
        ledger.record_frame(_frame("Different"), "frame:stable", "turn:1")


def test_schema_v5_snapshot_migrates_with_empty_identity_ledgers():
    memory = TIIEngine(ticks_per_game_day=24)
    snapshot = memory.to_dict()
    snapshot["schema_version"] = 5
    for key in (
        "entity_identity_state", "entity_identity_events",
        "entity_identity_event_dropped", "semantic_frame_ledger",
        "semantic_frame_event_dropped",
    ):
        snapshot.pop(key, None)

    restored = TIIEngine.from_dict(snapshot)
    assert restored.entity_identity_state == {
        "entities": {}, "mentions": {}, "redirects": {},
    }
    assert list(restored.entity_identity_events) == []
    assert list(restored.semantic_frame_ledger) == []

def test_split_mention_corrects_a_previously_linked_identity():
    memory = TIIEngine(ticks_per_game_day=24)
    ledger = EntityIdentityLedger(memory)
    entity = ledger.register_entity("Mishmish", "animal", actor="host")
    mention = ledger.record_frame(_frame(), "frame:1", "turn:1")
    mention_id = mention["mention_ids"][0]
    ledger.link_mention(mention_id, entity["entity_id"], actor="host")

    split = ledger.split_mention(
        mention_id, actor="host", evidence_refs=["manual-review:split-1"]
    )

    assert split["previous_entity_id"] == entity["entity_id"]
    assert split["canonical_entity_id"] != entity["entity_id"]
    assert ledger.resolve_mention(mention_id)["canonical_entity_id"] == split["canonical_entity_id"]

def test_identity_registry_capacity_is_explicit_and_does_not_silently_evict():
    memory = TIIEngine(ticks_per_game_day=24, memory_limit=1)
    ledger = EntityIdentityLedger(memory)
    ledger.register_entity("Mishmish", "animal", actor="host")
    with pytest.raises(RuntimeError, match="capacity"):
        ledger.register_entity("Sam", "person", actor="host")
    ledger.record_frame(_frame(), "frame:1", "turn:1")
    with pytest.raises(RuntimeError, match="capacity"):
        ledger.record_frame(_frame(), "frame:2", "turn:2")
    assert len(ledger.state["entities"]) == 1
    assert len(ledger.state["mentions"]) == 1


def test_snapshot_rejects_cyclic_canonical_identity_redirects():
    memory = TIIEngine(ticks_per_game_day=24)
    ledger = EntityIdentityLedger(memory)
    first = ledger.register_entity("Mishmish", "animal", actor="host")
    second = ledger.register_entity("Mish", "animal", actor="host")
    ledger.merge_entities(first["entity_id"], second["entity_id"], actor="host")
    snapshot = memory.to_dict()
    state = snapshot["entity_identity_state"]
    state["redirects"][second["entity_id"]] = first["entity_id"]
    state["entities"][second["entity_id"]]["status"] = "merged"
    state["entities"][second["entity_id"]]["merged_into"] = first["entity_id"]

    with pytest.raises(ValueError, match="SENTIENCE_ERR_CORRUPT_SNAPSHOT"):
        TIIEngine.from_dict(snapshot)

def test_homonymous_entities_remain_distinct_and_host_can_select_exact_identity():
    memory = TIIEngine(ticks_per_game_day=24)
    ledger = EntityIdentityLedger(memory)
    first = ledger.register_entity("Alex", "person", actor="host")
    second = ledger.register_entity("Alex", "person", actor="host")
    mention = ledger.record_frame(_frame("Alex", "person"), "frame:alex", "turn:1")
    mention_id = mention["mention_ids"][0]

    assert len(ledger.find_candidates("Alex", "person")) == 2
    assert ledger.resolve_mention(mention_id)["status"] == "unresolved"
    ledger.link_mention(mention_id, second["entity_id"], actor="host")
    assert ledger.resolve_mention(mention_id)["canonical_entity_id"] == second["entity_id"]
    assert ledger.resolve_mention(mention_id)["canonical_entity_id"] != first["entity_id"]

def test_reingestion_after_frame_history_eviction_preserves_existing_identity_link():
    memory = TIIEngine(ticks_per_game_day=24)
    ledger = EntityIdentityLedger(memory)
    entity = ledger.register_entity("Mishmish", "animal", actor="host")
    first = ledger.record_frame(_frame(), "frame:stable", "turn:1")
    mention_id = first["mention_ids"][0]
    ledger.link_mention(mention_id, entity["entity_id"], actor="host")

    # Simulate bounded frame-history eviction while the durable mention projection remains.
    memory.semantic_frame_ledger.clear()
    memory.semantic_frame_ledger_bytes = 0
    replay = ledger.record_frame(_frame(), "frame:stable", "turn:1")

    assert replay["idempotent"] is True
    assert ledger.resolve_mention(mention_id)["canonical_entity_id"] == entity["entity_id"]

def test_invalid_frame_entities_are_rejected_before_any_identity_mutation():
    memory = TIIEngine(ticks_per_game_day=24)
    ledger = EntityIdentityLedger(memory)
    invalid = _frame()
    invalid["entities"].append("not-an-entity")

    with pytest.raises(ValueError, match="entity must be an object"):
        ledger.record_frame(invalid, "frame:invalid", "turn:1")

    assert ledger.state["mentions"] == {}
    assert list(memory.entity_identity_events) == []
    assert list(memory.semantic_frame_ledger) == []

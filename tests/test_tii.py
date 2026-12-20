import json

import pytest

from burhan import (
    Decision,
    Evidence,
    KnowledgeNode,
    NPCBrain,
    Relationship,
    TII20,
    TIIEngine,
    UniversalCognitiveArchitecture,
    WorldObservation,
)


def test_tii_engine_records_knowledge_evidence_and_change():
    engine = TIIEngine(ticks_per_game_day=86400, seed=7)
    evidence = Evidence(source="sensor", evidence_level="verified_fact", confidence=0.9)
    node = engine.observe(
        "gate",
        {"open": False},
        source="sensor",
        evidence_level="verified_fact",
        confidence=0.9,
    )
    engine.observe(
        "gate",
        {"open": True},
        source="sensor",
        evidence_level="verified_fact",
        confidence=0.95,
    )
    relation = engine.connect(
        "gate",
        "affects",
        "route",
        evidence=[evidence],
        confidence=0.8,
        verified=True,
    )

    assert isinstance(node, KnowledgeNode)
    assert engine.knowledge_nodes["gate"].properties["open"] is True
    assert isinstance(relation, Relationship)
    assert relation.recorded_tick == engine.current_tick
    assert relation.recorded_sequence > 0
    assert len(engine.temporal_memory) == 1


def test_tii_prediction_decision_and_json_round_trip():
    engine = TIIEngine(ticks_per_game_day=86400, seed=3)
    prediction = engine.record_prediction(
        statement="Route is safe if gate stays open",
        domain="navigation",
        target_variable="route_safe",
        forecast_horizon="next 10 steps",
        probability=0.75,
        conditions={"gate_open": True},
        resolution_criteria={"target": True},
        confidence=0.8,
    )
    decision = engine.make_decision(
        goal="cross route",
        alternatives=[{"option": "wait"}, {"option": "cross"}],
        chosen_option="cross",
        reasons=["gate open"],
    )
    engine.resolve_prediction(prediction.prediction_id, True, error_measurement=0.25)
    engine.evaluate_decision(decision.decision_id, "crossed safely")

    restored = TIIEngine.from_dict(json.loads(json.dumps(engine.to_dict())))
    assert isinstance(restored.predictions[prediction.prediction_id], object)
    assert restored.predictions[prediction.prediction_id].status == "resolved"
    assert isinstance(restored.decisions[decision.decision_id], Decision)


def test_tii_persistence_loads_existing_state(tmp_path):
    path = tmp_path / "tii.json"
    engine = TIIEngine(ticks_per_game_day=86400, seed=5)
    engine.observe("cache", {"charged": True}, source="sensor")
    engine.save(path)

    with pytest.raises(ValueError, match="does not match persisted TII snapshot"):
        TIIEngine(ticks_per_game_day=100, persistence_path=str(path))
    restored = TIIEngine(ticks_per_game_day=86400, seed=99, persistence_path=str(path))
    assert restored.knowledge_nodes["cache"].properties["charged"] is True
    assert restored.persistence_path == path

    restored.working_memory["saved_again"] = True
    restored.save()
    reloaded = TIIEngine.load(str(path))
    assert reloaded.working_memory["saved_again"] is True


def test_tii_public_architecture_aliases_and_brain_integration():
    assert TII20 is TIIEngine
    assert UniversalCognitiveArchitecture is TIIEngine

    brain = NPCBrain(ticks_per_game_day=86400, seed=11)
    brain.step(
        WorldObservation(
            step=1,
            position=(1, 2),
            energy=80,
            max_energy=100,
            active_goal=(5, 5),
            scenario_name="tii-test",
        )
    )
    snapshot = brain.get_debug_snapshot()
    assert "tii" in snapshot
    assert snapshot["tii"]["node_count"] >= 1

    restored = NPCBrain.from_dict(json.loads(json.dumps(brain.to_dict())))
    assert restored.tii.working_memory["goal"] == "(5, 5)"




def test_npc_brain_audits_tick_evidence_without_blocking_deterministic_action():
    brain = NPCBrain(ticks_per_game_day=86400, seed=17)
    command = brain.step(WorldObservation(
        step=1,
        position=(2, 3),
        energy=80,
        max_energy=100,
        active_goal=(5, 5),
        visible_cells=[],
    ))

    snapshot = brain.get_debug_snapshot()
    assert snapshot["evidence_governance"]["decision"] == "abstain"
    assert snapshot["evidence_governance"]["verified_observation"] is False
    assert brain.tii.decisions
    latest = max(brain.tii.decisions.values(), key=lambda item: item.created_at)
    assert latest.chosen_option == command.action.value
    assert latest.risks["evidence_governance"]["decision"] == "abstain"



def test_memory_limit_bounds_persistent_collections_and_round_trips():
    engine = TIIEngine(ticks_per_game_day=86400, seed=13, memory_limit=3)

    for index in range(10):
        engine.observe("entity-%d" % index, {"value": index}, source="test")
        engine.connect("entity-%d" % index, "related_to", "anchor")
        engine.record_procedure(
            "procedure-%d" % index, ["step"], success_criteria={"done": True}
        )
        engine.record_prediction(
            statement="prediction %d" % index,
            domain="test",
            target_variable="outcome",
            forecast_horizon=1,
            probability=0.5,
            conditions={},
            resolution_criteria={},
        )
        engine.make_decision(
            goal="goal %d" % index,
            alternatives=[{"option": "a"}],
            chosen_option="a",
        )

    for index in range(10):
        engine.observe("repeated-entity", {"revision": index}, source="test")

    assert len(engine.knowledge_nodes) <= 3
    assert len(engine.semantic_memory) <= 3
    assert len(engine.evidence_memory) <= 3
    assert len(engine.relationships) <= 3
    assert len(engine.procedural_memory) <= 3
    assert len(engine.predictions) <= 3
    assert len(engine.decisions) <= 3
    assert len(engine.knowledge_nodes["repeated-entity"].evidence) <= 3
    assert len(engine.episodic_memory) <= 3
    assert len(engine.events) <= 3

    snapshot = json.loads(json.dumps(engine.to_dict()))
    assert snapshot["memory_limit"] == 3
    restored = TIIEngine.from_dict(snapshot)
    assert restored.memory_limit == 3
    assert len(restored.knowledge_nodes) <= 3
    assert len(restored.evidence_memory) <= 3


def test_non_finite_confidence_is_rejected_in_all_evidence_bearing_records():
    invalid_values = (float("nan"), float("inf"), float("-inf"))
    for value in invalid_values:
        with pytest.raises(ValueError, match="finite"):
            Evidence(source="sensor", confidence=value)
        with pytest.raises(ValueError, match="finite"):
            KnowledgeNode(node_id="n", node_type="fact", confidence=value)
        with pytest.raises(ValueError, match="finite"):
            Relationship(
                relationship_id="r", source_id="a", relation_type="rel",
                target_id="b", confidence=value,
            )
        engine = TIIEngine(ticks_per_game_day=86400)
        with pytest.raises(ValueError, match="finite"):
            engine.record_prediction(
                statement="test", domain="test", target_variable="x",
                forecast_horizon=1, probability=0.5, conditions={},
                resolution_criteria={}, confidence=value,
            )
        with pytest.raises(ValueError, match="finite"):
            engine.record_prediction(
                statement="test", domain="test", target_variable="x",
                forecast_horizon=1, probability=value, conditions={},
                resolution_criteria={}, confidence=0.5,
            )


def test_finite_confidence_values_are_clamped_not_rejected():
    assert Evidence(source="sensor", confidence=-2).confidence == 0.0
    assert Evidence(source="sensor", confidence=2).confidence == 1.0
    assert KnowledgeNode(node_id="n", node_type="fact", confidence=0.25).confidence == 0.25


def test_observe_normalizes_numeric_string_confidence_before_update():
    engine = TIIEngine(ticks_per_game_day=86400)
    node = engine.observe("fact", {"value": "known"}, confidence="0.75")
    assert node.confidence == 0.75
    assert node.evidence[-1].confidence == 0.75


def test_non_finite_event_time_and_validity_window_are_rejected():
    engine = TIIEngine(ticks_per_game_day=86400)
    with pytest.raises(ValueError, match="event_time"):
        engine.observe("gate", {"open": True}, event_time=float("nan"))
    with pytest.raises(ValueError, match="valid_from"):
        engine.connect("gate", "affects", "route", valid_from=float("inf"))
    with pytest.raises(ValueError, match="observed_at"):
        Evidence(source="sensor", observed_at=float("nan"))
    prediction = engine.record_prediction(
        statement="test", domain="test", target_variable="x",
        forecast_horizon=1, probability=0.5, conditions={},
        resolution_criteria={}, confidence=0.5,
    )
    with pytest.raises(ValueError, match="error_measurement"):
        engine.resolve_prediction(
            prediction.prediction_id, True, error_measurement=float("nan")
        )


def test_load_rejects_non_finite_timestamps(tmp_path):
    path = tmp_path / "bad-time.json"
    path.write_text(json.dumps({
        "schema_version": 3,
        "current_tick": 0,
        "current_sequence": 0,
        "ticks_per_game_day": 86400,
        "seed": 0,
        "memory_limit": 100,
        "created_at": float("nan"),
        "working_memory": {},
        "knowledge_nodes": [],
        "relationships": [],
        "predictions": [],
        "decisions": [],
        "evidence_memory": [],
        "events": [],
        "episodic_memory": [],
        "temporal_memory": [],
        "procedural_memory": {},
    }), encoding="utf-8")
    with pytest.raises(ValueError, match="SENTIENCE_ERR_CORRUPT_SNAPSHOT"):
        TIIEngine.load(str(path))


def test_superseding_observation_does_not_keep_old_confidence():
    engine = TIIEngine(ticks_per_game_day=86400)
    engine.observe("gate", {"open": False}, confidence=0.9)
    updated = engine.observe("gate", {"open": True}, confidence=0.2)
    assert updated.properties["open"] is True
    assert updated.confidence == 0.2
    corroborated = engine.observe("gate", {"open": True}, confidence=0.4)
    assert corroborated.confidence == 0.4




def test_ticks_per_game_day_is_required_and_positive():
    with pytest.raises(TypeError):
        TIIEngine()
    with pytest.raises(TypeError):
        NPCBrain()
    for invalid in (0, -1):
        with pytest.raises(ValueError, match="positive"):
            TIIEngine(ticks_per_game_day=invalid)
    for invalid in (True, 1.5, "10"):
        with pytest.raises(TypeError, match="integer"):
            TIIEngine(ticks_per_game_day=invalid)


def test_schema_v6_persists_logical_ticks_and_independent_sequences():
    engine = TIIEngine(ticks_per_game_day=100)
    engine.advance_tick()
    first = engine.observe("fact", {"value": 1})
    first_created_sequence = first.created_sequence
    engine.advance_tick()
    engine.observe("fact", {"value": 2})
    assert first.created_tick == 1
    assert first.updated_tick == 2
    assert first.updated_sequence > first_created_sequence
    snapshot = engine.to_dict()
    assert snapshot["schema_version"] == 6
    assert snapshot["current_tick"] == 2
    restored = TIIEngine.from_dict(json.loads(json.dumps(snapshot)))
    assert restored.current_tick == 2
    assert restored.current_sequence == engine.current_sequence
    assert restored.next_sequence() > engine.current_sequence
    assert restored.knowledge_nodes["fact"].updated_tick == 2


def test_eviction_uses_logical_tick_and_sequence_not_wall_clock():
    engine = TIIEngine(ticks_per_game_day=86400, memory_limit=1)
    old = engine.observe("old", {"v": 1})
    engine.advance_tick()
    new = engine.observe("new", {"v": 2})
    old.updated_at = 9999999999.0
    new.updated_at = 1.0
    engine._enforce_limits()
    assert "old" not in engine.knowledge_nodes
    assert "new" in engine.knowledge_nodes


def test_schema_v2_tii_snapshot_is_rejected():
    with pytest.raises(ValueError, match="SENTIENCE_ERR_LEGACY_FORMAT"):
        TIIEngine.from_dict({"schema_version": 2})


def test_npcbrain_v2_snapshot_is_rejected_before_tii_restore():
    with pytest.raises(ValueError, match="SENTIENCE_ERR_LEGACY_FORMAT"):
        NPCBrain.from_dict({"state_version": 2, "tii": {"schema_version": 3}})


def test_finalize_episode_does_not_advance_logical_tick():
    brain = NPCBrain(ticks_per_game_day=86400, seed=1)
    before = brain.tii.current_tick
    brain.finalize_episode("logical-time", True, 3)
    assert brain.tii.current_tick == before


def test_step_and_cached_fallback_advance_exactly_one_logical_tick():
    brain = NPCBrain(ticks_per_game_day=86400, seed=2)
    obs = WorldObservation(
        step=1, position=(0, 0), energy=100, max_energy=100,
        active_goal=(2, 2), visible_cells=[],
    )
    brain.step(obs)
    assert brain.tii.current_tick == 1
    brain.step_cached_fast(WorldObservation(
        step=2, position=(0, 0), energy=100, max_energy=100,
        active_goal=(2, 2), visible_cells=[],
    ))
    assert brain.tii.current_tick == 2



def test_npcbrain_tick_scale_validation_and_future_snapshot_rejection():
    with pytest.raises(ValueError, match="positive"):
        NPCBrain(ticks_per_game_day=0)
    with pytest.raises(TypeError, match="integer"):
        NPCBrain(ticks_per_game_day=True)
    with pytest.raises(ValueError, match="SENTIENCE_ERR_FUTURE_FORMAT"):
        NPCBrain.from_dict({"state_version": 4})
    with pytest.raises(ValueError, match="SENTIENCE_ERR_FUTURE_FORMAT"):
        TIIEngine.from_dict({"schema_version": 7})


def test_schema_v3_rejects_missing_required_envelope_fields():
    with pytest.raises(ValueError, match="SENTIENCE_ERR_CORRUPT_SNAPSHOT"):
        TIIEngine.from_dict({"schema_version": 3})


def test_global_sequence_breaks_same_tick_eviction_ties():
    engine = TIIEngine(ticks_per_game_day=86400, memory_limit=2)
    first = engine.observe("first", {"v": 1})
    second = engine.observe("second", {"v": 2})
    first.updated_at = 9999999999.0
    second.updated_at = 1.0
    engine.memory_limit = 1
    engine._enforce_limits()
    assert "first" not in engine.knowledge_nodes
    assert "second" in engine.knowledge_nodes


def test_creation_and_update_sequences_are_distinct_and_persisted():
    engine = TIIEngine(ticks_per_game_day=100)
    node = engine.observe("fact", {"v": 1})
    assert node.created_sequence < node.updated_sequence
    procedure = engine.record_procedure("routine", ["one"])
    created_sequence = procedure["created_sequence"]
    updated_sequence = procedure["updated_sequence"]
    engine.advance_tick()
    procedure = engine.record_procedure("routine", ["one", "two"])
    assert procedure["created_sequence"] == created_sequence
    assert procedure["updated_sequence"] > updated_sequence
    assert procedure["updated_tick"] == 1
    restored = TIIEngine.from_dict(json.loads(json.dumps(engine.to_dict())))
    assert restored.procedural_memory["routine"]["created_sequence"] == created_sequence
    assert restored.procedural_memory["routine"]["updated_sequence"] == procedure["updated_sequence"]



def test_schema_v3_snapshot_migrates_with_empty_durable_fact_ledger():
    engine = TIIEngine(ticks_per_game_day=24)
    snapshot = engine.to_dict()
    snapshot["schema_version"] = 3
    snapshot.pop("fact_ledger", None)
    snapshot.pop("fact_ledger_dropped", None)
    snapshot.pop("decision_events", None)
    snapshot.pop("decision_event_dropped", None)
    snapshot.pop("decision_status", None)

    restored = TIIEngine.from_dict(snapshot)
    assert not restored.fact_ledger
    assert restored.fact_ledger_dropped == 0
    assert not restored.decision_events
    assert restored.decision_event_dropped == 0
    assert not restored.decision_status


def test_fact_ledger_events_are_validated_and_idempotent():
    engine = TIIEngine(ticks_per_game_day=24)
    event = {
        "event_id": "event-1", "event_type": "assertion",
        "entity": "project", "slot": "name", "fact_key": "project::name",
        "value": "BURHAN", "source": "user_input",
        "evidence_level": "user_reported", "confidence": 0.9,
        "turn_id": "turn:1", "recorded_at": 100.0, "valid_from": 100.0,
        "valid_until": None, "supersedes_event_id": None,
    }
    first = engine.append_fact_event(event)
    second = engine.append_fact_event(event)
    assert first == second
    assert first["recorded_sequence"] > 0
    assert len(engine.fact_ledger) == 1
    invalid = dict(event, event_id="event-2", confidence=float("nan"))
    with pytest.raises(ValueError):
        engine.append_fact_event(invalid)



def test_schema_v4_requires_durable_fact_ledger_envelope():
    snapshot = TIIEngine(ticks_per_game_day=24).to_dict()
    snapshot["schema_version"] = 4
    snapshot.pop("decision_events")
    snapshot.pop("decision_event_dropped")
    snapshot.pop("decision_status")
    snapshot.pop("fact_ledger")
    with pytest.raises(ValueError, match="SENTIENCE_ERR_CORRUPT_SNAPSHOT"):
        TIIEngine.from_dict(snapshot)


def test_schema_v5_requires_decision_journal_envelope():
    snapshot = TIIEngine(ticks_per_game_day=24).to_dict()
    snapshot.pop("decision_events")
    with pytest.raises(ValueError, match="SENTIENCE_ERR_CORRUPT_SNAPSHOT"):
        TIIEngine.from_dict(snapshot)

def test_schema_v5_snapshot_migrates_to_v6_with_empty_identity_ledgers():
    engine = TIIEngine(ticks_per_game_day=24)
    engine.append_fact_event({
        "event_id": "legacy-v5-fact",
        "event_type": "assertion",
        "entity": "project",
        "slot": "name",
        "fact_key": "project::name",
        "value": "BURHAN",
        "source": "user_input",
        "evidence_level": "user_reported",
        "confidence": 0.9,
        "turn_id": "turn:1",
        "recorded_at": 100.0,
        "valid_from": 100.0,
        "valid_until": None,
        "supersedes_event_id": None,
    })
    snapshot = engine.to_dict()
    snapshot["schema_version"] = 5
    for key in (
        "entity_identity_state",
        "entity_identity_events",
        "entity_identity_event_dropped",
        "semantic_frame_ledger",
        "semantic_frame_event_dropped",
    ):
        snapshot.pop(key)

    restored = TIIEngine.from_dict(snapshot)
    assert restored.to_dict()["schema_version"] == 6
    assert len(restored.fact_ledger) == 1
    assert restored.fact_ledger[0]["event_id"] == "legacy-v5-fact"
    assert restored.entity_identity_state == {
        "entities": {}, "mentions": {}, "redirects": {},
    }
    assert not restored.entity_identity_events
    assert not restored.semantic_frame_ledger
    assert restored.entity_identity_event_dropped == 0
    assert restored.semantic_frame_event_dropped == 0


def test_decision_lifecycle_is_append_only_bounded_and_survives_episode_reset():
    engine = TIIEngine(ticks_per_game_day=24, memory_limit=8)
    decision = engine.make_decision(
        goal="restore network service",
        alternatives=[{"tool": "inspect_dns"}],
        chosen_option="inspect_dns",
        reasons=["diagnostic step before intervention"],
        constraints={"allowlisted": True},
        assumptions={"dns_is_relevant": True},
        risks={"service_interruption": "low"},
        reversible=False,
        affected_parties=["operator", "service_users"],
        predicted_outcomes={"dns_resolution": "restored"},
    )
    states = [
        ("awaiting_approval", "host_policy"),
        ("authorized", "human_approval"),
        ("executing", "runtime"),
        ("succeeded", "runtime"),
    ]
    for status, actor in states:
        engine.record_decision_event(
            decision.decision_id, status, actor=actor,
            payload={"tool": "inspect_dns"},
            evidence_refs=["fact:network-configuration"],
        )
    engine.reset_episode()
    snapshot = json.loads(json.dumps(engine.to_dict()))
    restored = TIIEngine.from_dict(snapshot)

    assert restored.decision_status[decision.decision_id] == "succeeded"
    restored_decision = restored.decisions[decision.decision_id]
    assert restored_decision.lifecycle_status == "succeeded"
    assert restored_decision.authorization_status == "authorized"
    assert restored_decision.affected_parties == ["operator", "service_users"]
    assert restored_decision.predicted_outcomes == {"dns_resolution": "restored"}
    assert [
        event["status"] for event in restored.decision_events
        if event["decision_id"] == decision.decision_id
    ] == ["proposed"] + [status for status, _ in states]
    with pytest.raises(ValueError, match="invalid decision lifecycle transition"):
        restored.record_decision_event(
            decision.decision_id, "executing", actor="runtime",
        )

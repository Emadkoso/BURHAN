import time

import pytest

from burhan.fact_lifecycle import FactLifecycleManager
from burhan.knowledge_ledger import TemporalKnowledgeLedger
from burhan.tii import TIIEngine


def test_fact_ledger_survives_episode_reset_and_rebuilds_current_projection():
    memory = TIIEngine(ticks_per_game_day=24)
    manager = FactLifecycleManager(memory)
    manager.observe_fact("project", "codename", "ORBIT-42", "turn:1")

    memory.reset_episode()

    restored_manager = FactLifecycleManager(memory)
    current = restored_manager.current("project", "codename")
    assert current is not None
    assert current["value"] == "ORBIT-42"
    assert current["status"] == "ACTIVE"
    assert memory.working_memory["fact_lifecycle_v1"]["project::codename"]["value"] == "ORBIT-42"


def test_fact_ledger_separates_valid_time_from_knowledge_time():
    memory = TIIEngine(ticks_per_game_day=24)
    ledger = TemporalKnowledgeLedger(memory)
    start = time.time() - 100.0

    first = ledger.record(
        "project", "status", "draft", "turn:1",
        source="user_input", evidence_level="user_reported", confidence=0.9,
        valid_from=start,
    )
    second = ledger.record(
        "project", "status", "approved", "turn:2",
        source="user_input", evidence_level="user_reported", confidence=0.9,
        change_type="correction", valid_from=start + 10.0,
    )

    before_effective_time = ledger.query(
        "project", "status", as_of=start + 5.0, known_at=second["event"]["recorded_at"]
    )
    after_effective_time = ledger.query(
        "project", "status", as_of=start + 15.0, known_at=second["event"]["recorded_at"]
    )
    before_burhan_knew = ledger.query(
        "project", "status", as_of=start + 15.0,
        known_at=second["event"]["recorded_at"],
        known_sequence=first["event"]["recorded_sequence"],
    )

    assert before_effective_time["fact"]["value"] == "draft"
    assert after_effective_time["fact"]["value"] == "approved"
    assert before_burhan_knew["fact"]["value"] == "draft"


def test_fact_ledger_history_is_unbounded_by_legacy_one_hundred_version_cap():
    memory = TIIEngine(ticks_per_game_day=24, memory_limit=256)
    manager = FactLifecycleManager(memory)
    manager.observe_fact("project", "version", "v0", "turn:0")
    for index in range(1, 115):
        manager.observe_fact(
            "project", "version", "v%d" % index, "turn:%d" % index,
            change_type="correction",
        )
    current = manager.current("project", "version")
    assert current["value"] == "v114"
    assert len(current["history"]) == 114
    assert len(memory.fact_ledger) == 115


def test_fact_ledger_is_bounded_and_reports_evicted_events():
    memory = TIIEngine(ticks_per_game_day=24, memory_limit=2)
    manager = FactLifecycleManager(memory)
    manager.observe_fact("a", "value", "one", "turn:1")
    manager.observe_fact("b", "value", "two", "turn:2")
    manager.observe_fact("c", "value", "three", "turn:3")

    assert len(memory.fact_ledger) == 2
    assert memory.fact_ledger_dropped == 1
    restored = TIIEngine.from_dict(memory.to_dict())
    assert restored.fact_ledger_dropped == 1
    assert manager.current("a", "value") is None
    current = manager.current("c", "value")
    assert current["value"] == "three"
    assert current["history_may_be_truncated"] is True


def test_fact_ledger_persists_through_tii_snapshot_round_trip(tmp_path):
    path = tmp_path / "tii-ledger.json"
    memory = TIIEngine(ticks_per_game_day=24)
    manager = FactLifecycleManager(memory)
    manager.observe_fact("archive", "code", "6BTGLS8E-05", "turn:1")
    memory.save(str(path))

    restored = TIIEngine.load(str(path))
    current = FactLifecycleManager(restored).current("archive", "code")
    assert current["value"] == "6BTGLS8E-05"
    assert restored.to_dict()["schema_version"] == 5
    assert restored.fact_ledger[0]["recorded_sequence"] == memory.fact_ledger[0]["recorded_sequence"]


def test_legacy_working_memory_facts_are_migrated_into_durable_ledger():
    memory = TIIEngine(ticks_per_game_day=24)
    memory.working_memory["fact_lifecycle_v1"] = {
        "pet_name": {
            "entity": "pet", "slot": "pet_name", "key": "pet_name",
            "value": "Mishmish", "status": "ACTIVE",
            "source": "user_input", "evidence_level": "user_reported",
            "confidence": 0.9, "created_at": 10.0, "updated_at": 10.0,
            "timestamp": 10.0, "turn_id": "legacy:1",
            "evidence_node_id": "legacy-node", "change_type": "assertion",
            "history": [],
        }
    }

    manager = FactLifecycleManager(memory)
    assert manager.current("pet_name")["value"] == "Mishmish"
    assert len(memory.fact_ledger) == 1


def test_fact_ledger_rejects_invalid_time_intervals_and_sources():
    memory = TIIEngine(ticks_per_game_day=24)
    manager = FactLifecycleManager(memory)
    with pytest.raises(ValueError, match="later than"):
        manager.observe_fact(
            "project", "status", "draft", "turn:1",
            valid_from=20.0, valid_until=20.0,
        )
    with pytest.raises(ValueError, match="untrusted source"):
        manager.observe_fact(
            "project", "status", "draft", "turn:2", source="model_output",
        )



def test_future_effective_assertions_are_rejected_until_scheduling_is_supported():
    memory = TIIEngine(ticks_per_game_day=24)
    ledger = TemporalKnowledgeLedger(memory)
    with pytest.raises(ValueError, match="later than recorded_at"):
        ledger.record(
            "project", "launch_state", "planned", "turn:1",
            source="user_input", evidence_level="user_reported", confidence=0.9,
            valid_from=time.time() + 100.0,
        )


def test_overlapping_imported_assertions_return_conflict_not_arbitrary_value():
    memory = TIIEngine(ticks_per_game_day=24)
    ledger = TemporalKnowledgeLedger(memory)
    future = time.time() + 100.0
    for event_id, value, turn_id in (
        ("scheduled-1", "planned", "turn:1"),
        ("scheduled-2", "cancelled", "turn:2"),
    ):
        memory.append_fact_event({
            "event_id": event_id, "event_type": "assertion",
            "entity": "project", "slot": "launch_state",
            "fact_key": "project::launch_state", "value": value,
            "source": "user_input", "evidence_level": "user_reported",
            "confidence": 0.9, "turn_id": turn_id,
            "recorded_at": time.time(), "valid_from": future,
            "valid_until": None, "supersedes_event_id": None,
        })

    result = ledger.query("project", "launch_state", as_of=future + 20.0)
    assert result["status"] == "conflict"
    assert len(result["facts"]) == 2

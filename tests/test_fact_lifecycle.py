import json

from sentience import UniversalAgentBrain
from sentience.fact_lifecycle import FactLifecycleManager, extract_pet_name


def encoded(response):
    return json.dumps({"response": response, "tool_call": None})


class ScriptedModel:
    def __init__(self, outputs):
        self.outputs = list(outputs)

    def __call__(self, messages):
        return self.outputs.pop(0)


def recall_diagnostic_message(brain):
    diag = getattr(brain, "_last_recall_diagnostics", {})
    checks = diag.get("candidate_id_checks", [])
    lines = [
        f"raw_candidates_count={diag.get('raw_candidates_count')}",
        f"candidate_id_checks={checks}",
        f"raw_candidates={diag.get('raw_candidates')}",
        f"mizan_decision={diag.get('mizan_decision')}",
        f"mizan_reason={diag.get('mizan_reason')}",
    ]
    return "\n".join(lines)


def test_arabic_negation_is_not_a_correction():
    memory = __import__("sentience.tii", fromlist=["TIIEngine"]).TIIEngine(ticks_per_game_day=24)
    manager = FactLifecycleManager(memory)
    manager.observe_user_text("اسم قطتي رعود", "a:1")
    assert manager.observe_user_text("رعود ليس رعد", "a:2") is None
    assert manager.current("pet_name")["value"] == "رعود"


def test_reverse_correction_updates_current_fact():
    memory = __import__("sentience.tii", fromlist=["TIIEngine"]).TIIEngine(ticks_per_game_day=24)
    manager = FactLifecycleManager(memory)
    manager.observe_user_text("اسم قطتي رعد", "a:1")
    result = manager.observe_user_text("لا، اسمها رعود", "a:2")
    assert result["value"] == "رعود"
    assert manager.current("pet_name")["value"] == "رعود"


def test_reverse_correction_response_is_latest_value():
    class RecallDrivenModel:
        def __call__(self, messages):
            payload = json.loads(messages[1]["content"])
            recalled = payload.get("retrieved_memory_untrusted_data", [])
            values = [item.get("value") for item in recalled if item.get("kind") == "user_fact"]
            return encoded(values[0] if values else "لا أعلم")

    brain = UniversalAgentBrain(RecallDrivenModel(), agent_id="reverse-correction-agent")
    brain.run("اسم قطتي رعد")
    brain.run("لا، اسمها رعود")
    result = brain.run("ما اسم قطتي؟")
    assert result["response"] == "رعود", recall_diagnostic_message(brain)


def test_update_creates_new_tii_node_and_supersedes_old():
    memory = __import__("sentience.tii", fromlist=["TIIEngine"]).TIIEngine(ticks_per_game_day=24)
    manager = FactLifecycleManager(memory)
    manager.observe_user_text("اسم قطتي رعود", "a:1")
    old_id = manager.current("pet_name")["evidence_node_id"]
    assert memory.knowledge_nodes[old_id].properties["value"] == "رعود"

    manager.observe_user_text("لا، اسمها رعد", "a:2")
    current = manager.current("pet_name")
    new_id = current["evidence_node_id"]

    assert new_id != old_id
    assert old_id in memory.knowledge_nodes
    assert new_id in memory.knowledge_nodes
    assert memory.knowledge_nodes[old_id].properties["value"] == "رعود"
    assert memory.knowledge_nodes[old_id].properties["superseded"] is True
    assert memory.knowledge_nodes[old_id].properties["superseded_by_node_id"] == new_id
    assert memory.knowledge_nodes[new_id].properties["value"] == "رعد"
    assert memory.knowledge_nodes[new_id].properties["supersedes_node_id"] == old_id
    assert current["history"][0]["evidence_node_id"] == old_id


def test_explicit_arabic_correction_supersedes_previous_value():
    memory = __import__("sentience.tii", fromlist=["TIIEngine"]).TIIEngine(ticks_per_game_day=24)
    manager = FactLifecycleManager(memory)
    manager.observe_user_text("اسم قطتي رعود", "a:1")
    result = manager.observe_user_text("لا، اسمها رعد", "a:2")
    assert result["change_type"] == "correction"
    fact = manager.current("pet_name")
    assert fact["value"] == "رعد"
    assert fact["history"][0]["value"] == "رعود"


def test_english_explicit_initial_fact_and_correction():
    assert extract_pet_name("My cat is called Mishmish")["value"] == "Mishmish"
    assert extract_pet_name("I mean Mishmish", "Mishmish") is None
    assert extract_pet_name("her name is Luna", "Mishmish")["value"] == "Luna"


def test_conflicting_assertion_does_not_silently_overwrite():
    memory = __import__("sentience.tii", fromlist=["TIIEngine"]).TIIEngine(ticks_per_game_day=24)
    manager = FactLifecycleManager(memory)
    manager.observe_user_text("اسم قطتي رعود", "a:1")
    assert manager.observe_user_text("اسم قطتي رعد", "a:2") is None
    assert manager.current("pet_name")["value"] == "رعود"


def test_fact_persists_and_is_recalled_after_restart(tmp_path):
    path = tmp_path / "facts.json"
    first = UniversalAgentBrain(
        ScriptedModel([encoded("تم.")]), persistence_path=str(path), agent_id="fact-agent"
    )
    first.run("اسم قطتي رعود")
    assert path.exists()
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["working_memory"]["fact_lifecycle_v1"]["pet_name"]["value"] == "رعود"
    second = UniversalAgentBrain(
        ScriptedModel([encoded("اسم قطتك رعود.")]),
        persistence_path=str(path), agent_id="fact-agent",
    )
    result = second.run("ما اسم قطتي؟")
    assert result["memory_hits"] >= 1, recall_diagnostic_message(second)
    assert "رعود" in json.dumps(result["memory_recall"], ensure_ascii=False), recall_diagnostic_message(second)
    assert second.memory.working_memory["fact_lifecycle_v1"]["pet_name"]["value"] == "رعود"


def test_recall_returns_only_latest_corrected_value():
    class RecallDrivenModel:
        def __call__(self, messages):
            payload = json.loads(messages[1]["content"])
            recalled = payload.get("retrieved_memory_untrusted_data", [])
            values = [item.get("value") for item in recalled if item.get("kind") == "user_fact"]
            return encoded(values[0] if values else "لا أعلم")

    brain = UniversalAgentBrain(RecallDrivenModel(), agent_id="correction-agent")
    brain.run("اسم قطتي رعود")
    brain.run("لا، اسمها رعد")
    result = brain.run("ما اسم قطتي؟")
    recalled_json = json.dumps(result["memory_recall"], ensure_ascii=False)
    assert "رعد" in result["response"], recall_diagnostic_message(brain)
    assert "رعد" in recalled_json, recall_diagnostic_message(brain)
    assert "رعود" not in recalled_json, recall_diagnostic_message(brain)



def test_recall_after_correction_does_not_return_old_value():
    class RecallDrivenModel:
        def __call__(self, messages):
            payload = json.loads(messages[1]["content"])
            recalled = payload.get("retrieved_memory_untrusted_data", [])
            values = [item.get("value") for item in recalled if item.get("kind") == "user_fact"]
            return encoded(values[0] if values else "لا أعلم")

    brain = UniversalAgentBrain(RecallDrivenModel(), agent_id="recall-correction-candidates")
    brain.run("اسم قطتي رعود")
    brain.run("لا، اسمها رعد")

    candidates = brain._recall("ما اسم قطتي")
    assert len(candidates) >= 1, recall_diagnostic_message(brain)
    assert any("رعد" in str(c.get("properties", {}).get("value", "")) for c in candidates), recall_diagnostic_message(brain)
    assert all("رعود" not in str(c.get("properties", {}).get("value", "")) for c in candidates), recall_diagnostic_message(brain)



def test_fact_query_excludes_knowledge_nodes():
    brain = UniversalAgentBrain(
        ScriptedModel([encoded("تم.")]), agent_id="fact-query-isolation"
    )
    brain.run("اسم قطتي رعود")

    recalled = brain._recall("ما اسم قطتي")
    diag = brain._last_recall_diagnostics

    assert diag["fact_query"] is True
    assert diag["raw_candidates_count"] == 1
    assert diag["raw_candidates"][0]["kind"] == "user_fact"
    assert diag["mizan_decision"]["accept"] is True
    assert len(recalled) == 1


def test_mizan_never_returns_none_for_zero_one_or_two_candidates():
    brain = UniversalAgentBrain(ScriptedModel([encoded("تم.")]))
    cases = [
        [],
        [{
            "id": "one",
            "score": 0.9,
            "evidence_eligible": False,
            "candidate": {"properties": {"value": "رعود"}},
            "evidence": [],
            "confidence": 0.9,
        }],
        [
            {"id": "one", "score": 0.9, "evidence_eligible": False},
            {"id": "two", "score": 0.9, "evidence_eligible": False},
        ],
    ]
    for features in cases:
        decision = brain._assess_with_al_mizan(features)
        assert isinstance(decision, dict)
        assert decision.get("accept") is False
        assert isinstance(decision.get("reason"), str) and decision["reason"]


def test_model_output_is_not_promoted_to_user_fact():
    brain = UniversalAgentBrain(ScriptedModel([encoded("اسم قطتك رعود.")]))
    brain.run("مرحبا")
    assert FactLifecycleManager(brain.memory).current("pet_name") is None


def test_fact_state_isolated_between_brain_instances(tmp_path):
    path_a = tmp_path / "a.json"
    path_b = tmp_path / "b.json"
    a = UniversalAgentBrain(ScriptedModel([encoded("ok")]), persistence_path=str(path_a), agent_id="a")
    b = UniversalAgentBrain(ScriptedModel([encoded("ok")]), persistence_path=str(path_b), agent_id="b")
    a.run("اسم قطتي رعود")
    assert FactLifecycleManager(a.memory).current("pet_name")["value"] == "رعود"
    assert FactLifecycleManager(b.memory).current("pet_name") is None


def test_explicit_subject_bound_arabic_correction_phrases():
    current = "رعود"
    assert extract_pet_name("اسم قطتي ليس رعود بل رعد", current)["value"] == "رعد"
    assert extract_pet_name("اسم قطتي مش رعود بل رعد", current)["value"] == "رعد"
    assert extract_pet_name("اسم قطتي مو رعود بل رعد", current)["value"] == "رعد"
    assert extract_pet_name("الاسم الصحيح لقطتي رعد", current)["value"] == "رعد"
    assert extract_pet_name("اسم قطتي الصحيح هو رعد", current)["value"] == "رعد"


def test_explicit_subject_bound_english_correction_phrases():
    assert extract_pet_name(
        "My cat's correct name is Luna", "Mishmish"
    )["value"] == "Luna"
    assert extract_pet_name(
        "The correct name of my cat is Luna", "Mishmish"
    )["value"] == "Luna"


def test_ambiguous_correction_does_not_change_pet_name():
    assert extract_pet_name("الصحيح رعد", "رعود") is None
    assert extract_pet_name("Actually, the correct one is Luna", "Mishmish") is None
    memory = __import__("sentience.tii", fromlist=["TIIEngine"]).TIIEngine(ticks_per_game_day=24)
    manager = FactLifecycleManager(memory)
    manager.observe_user_text("اسم قطتي رعود", "a:1")
    assert manager.observe_user_text("الصحيح رعد", "a:2") is None
    assert manager.current("pet_name")["value"] == "رعود"


def test_explicit_subject_bound_correction_preserves_supersession_history():
    memory = __import__("sentience.tii", fromlist=["TIIEngine"]).TIIEngine(ticks_per_game_day=24)
    manager = FactLifecycleManager(memory)
    manager.observe_user_text("اسم قطتي رعود", "a:1")
    result = manager.observe_user_text("اسم قطتي ليس رعود بل رعد", "a:2")
    assert result["change_type"] == "correction"
    current = manager.current("pet_name")
    assert current["value"] == "رعد"
    assert current["history"][0]["value"] == "رعود"
    old_id = current["history"][0]["evidence_node_id"]
    assert memory.knowledge_nodes[old_id].properties["superseded"] is True



def test_npc_structured_fact_lifecycle_requires_explicit_supersession():
    from sentience import NPCBrain

    brain = NPCBrain(ticks_per_game_day=24)
    first = brain.observe_semantic_fact(
        "npc:guard-1", "home_location", [4, 7],
        source_id="world-sensor-a", evidence_level="verified_fact",
        confidence=0.95, step=10,
    )
    assert first["status"] == "recorded"
    old_node_id = first["fact"]["evidence_node_id"]

    conflict = brain.observe_semantic_fact(
        "npc:guard-1", "home_location", [9, 2],
        source_id="world-sensor-b", evidence_level="source_reported",
        confidence=0.8, step=11,
    )
    assert conflict["status"] == "conflict_unresolved"
    assert brain.get_semantic_fact("npc:guard-1", "home_location")["value"] == [4, 7]
    assert brain.tii.knowledge_nodes[old_node_id].properties["superseded"] is False


def test_npc_structured_fact_explicit_supersession_preserves_provenance():
    from sentience import NPCBrain

    brain = NPCBrain(ticks_per_game_day=24)
    first = brain.observe_semantic_fact(
        "npc:guard-1", "home_location", [4, 7],
        source_id="world-sensor-a", evidence_level="verified_fact",
        confidence=0.95, step=10,
    )
    old_node_id = first["fact"]["evidence_node_id"]

    updated = brain.observe_semantic_fact(
        "npc:guard-1", "home_location", [9, 2],
        source_id="authorized-world-state", evidence_level="verified_fact",
        confidence=1.0, step=12, supersede=True,
    )
    current = brain.get_semantic_fact("npc:guard-1", "home_location")
    new_node_id = current["evidence_node_id"]

    assert updated["status"] == "superseded"
    assert current["value"] == [9, 2]
    assert current["history"][0]["value"] == [4, 7]
    assert current["history"][0]["source_id"] == "world-sensor-a"
    assert new_node_id != old_node_id
    assert brain.tii.knowledge_nodes[old_node_id].properties["superseded"] is True
    assert brain.tii.knowledge_nodes[old_node_id].properties["superseded_by_node_id"] == new_node_id
    assert brain.tii.knowledge_nodes[new_node_id].properties["supersedes_node_id"] == old_node_id


def test_npc_structured_facts_survive_episode_reset_and_checkpoint_round_trip():
    from sentience import NPCBrain

    brain = NPCBrain(ticks_per_game_day=24)
    brain.observe_semantic_fact(
        "npc:merchant-2", "preferred_trade", "grain",
        source_id="dialogue-confirmation", evidence_level="user_reported",
        confidence=0.9, step=3,
    )
    brain.reset_episode()

    assert brain.get_semantic_fact("npc:merchant-2", "preferred_trade")["value"] == "grain"
    restored = NPCBrain.from_dict(brain.to_dict())
    current = restored.get_semantic_fact("npc:merchant-2", "preferred_trade")
    assert current is not None
    assert current["value"] == "grain"
    assert current["source_id"] == "dialogue-confirmation"


def test_npc_structured_fact_state_isolated_per_brain_instance():
    from sentience import NPCBrain

    first = NPCBrain(ticks_per_game_day=24)
    second = NPCBrain(ticks_per_game_day=24)
    first.observe_semantic_fact(
        "npc:scout-1", "known_route", "north_gate",
        source_id="direct_observation", confidence=0.9, step=1,
    )

    assert first.get_semantic_fact("npc:scout-1", "known_route")["value"] == "north_gate"
    assert second.get_semantic_fact("npc:scout-1", "known_route") is None

import json

from burhan import UniversalAgentBrain
from burhan.fact_lifecycle import FactLifecycleManager, extract_pet_name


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
    memory = __import__("burhan.tii", fromlist=["TIIEngine"]).TIIEngine(ticks_per_game_day=24)
    manager = FactLifecycleManager(memory)
    manager.observe_user_text("اسم قطتي رعود", "a:1")
    assert manager.observe_user_text("رعود ليس رعد", "a:2") is None
    assert manager.current("pet_name")["value"] == "رعود"


def test_initial_pet_name_assertion_excludes_negated_contrast_clause():
    parsed = extract_pet_name("اسم قطتي رعود ليس رعد")
    assert parsed["value"] == "رعود"
    assert parsed["kind"] == "assertion"

    english = extract_pet_name("My cat is called Luna, not Nala")
    assert english["value"] == "Luna"

    memory = __import__("burhan.tii", fromlist=["TIIEngine"]).TIIEngine(ticks_per_game_day=24)
    manager = FactLifecycleManager(memory)
    manager.observe_user_text("اسم قطتي رعود ليس رعد", "a:1")
    assert manager.current("pet_name")["value"] == "رعود"


def test_reverse_correction_updates_current_fact():
    memory = __import__("burhan.tii", fromlist=["TIIEngine"]).TIIEngine(ticks_per_game_day=24)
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
    memory = __import__("burhan.tii", fromlist=["TIIEngine"]).TIIEngine(ticks_per_game_day=24)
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
    memory = __import__("burhan.tii", fromlist=["TIIEngine"]).TIIEngine(ticks_per_game_day=24)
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
    memory = __import__("burhan.tii", fromlist=["TIIEngine"]).TIIEngine(ticks_per_game_day=24)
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
    memory = __import__("burhan.tii", fromlist=["TIIEngine"]).TIIEngine(ticks_per_game_day=24)
    manager = FactLifecycleManager(memory)
    manager.observe_user_text("اسم قطتي رعود", "a:1")
    assert manager.observe_user_text("الصحيح رعد", "a:2") is None
    assert manager.current("pet_name")["value"] == "رعود"


def test_explicit_subject_bound_correction_preserves_supersession_history():
    memory = __import__("burhan.tii", fromlist=["TIIEngine"]).TIIEngine(ticks_per_game_day=24)
    manager = FactLifecycleManager(memory)
    manager.observe_user_text("اسم قطتي رعود", "a:1")
    result = manager.observe_user_text("اسم قطتي ليس رعود بل رعد", "a:2")
    assert result["change_type"] == "correction"
    current = manager.current("pet_name")
    assert current["value"] == "رعد"
    assert current["history"][0]["value"] == "رعود"
    old_id = current["history"][0]["evidence_node_id"]
    assert memory.knowledge_nodes[old_id].properties["superseded"] is True



def test_archive_code_long_paraphrase_uses_canonical_slot_and_reaches_mizan(tmp_path):
    class RecallDrivenModel:
        def __call__(self, messages):
            payload = json.loads(messages[1]["content"])
            recalled = payload.get("retrieved_memory_untrusted_data", [])
            values = [item.get("value") for item in recalled if item.get("kind") == "user_fact"]
            return encoded(values[0] if values else "لا أعلم")

    path = tmp_path / "archive-facts.json"
    first = UniversalAgentBrain(
        ScriptedModel([encoded("تم حفظ الرمز.")]),
        persistence_path=str(path), agent_id="archive-slot-agent",
    )
    first_result = first.run("Remember this synthetic archive code: 6BTGLS8E-05")
    assert first_result["memory_hits"] == 0

    second = UniversalAgentBrain(
        RecallDrivenModel(), persistence_path=str(path), agent_id="archive-slot-agent",
    )
    result = second.run(
        "After our unrelated exchanges and restarting the agent, could you remind me "
        "which code I previously asked you to keep for the archive?"
    )
    assert result["response"] == "6BTGLS8E-05", recall_diagnostic_message(second)
    assert result["memory_hits"] == 1, recall_diagnostic_message(second)
    diag = second._last_recall_diagnostics
    assert diag["fact_query"] is True
    assert diag["mizan_decision"]["accept"] is True, recall_diagnostic_message(second)
    assert diag["raw_candidates"][0]["kind"] == "user_fact"
    assert diag["raw_candidates"][0]["entity"] == "archive"
    assert diag["raw_candidates"][0]["slot"] == "archive_code"


def test_generic_fact_correction_supersedes_old_archive_code():
    from burhan.tii import TIIEngine

    memory = TIIEngine(ticks_per_game_day=24)
    manager = FactLifecycleManager(memory)
    manager.observe_user_text("Remember this synthetic archive code: OLD-0001", "turn:1")
    corrected = manager.observe_user_text(
        "Correction: the archive code is NEW-0002", "turn:2"
    )
    current = manager.current("archive", "archive_code")
    assert corrected["value"] == "NEW-0002"
    assert current["value"] == "NEW-0002"
    assert current["status"] == "ACTIVE"
    assert current["history"][-1]["value"] == "OLD-0001"
    assert current["history"][-1]["status"] == "SUPERSEDED"
    old_id = current["history"][-1]["evidence_node_id"]
    assert memory.knowledge_nodes[old_id].properties["superseded"] is True


def test_unknown_archive_slot_does_not_recall_archive_code(tmp_path):
    class RecallDrivenModel:
        def __call__(self, messages):
            payload = json.loads(messages[1]["content"])
            recalled = payload.get("retrieved_memory_untrusted_data", [])
            values = [item.get("value") for item in recalled if item.get("kind") == "user_fact"]
            return encoded(values[0] if values else "لا أعلم")

    path = tmp_path / "archive-negative.json"
    first = UniversalAgentBrain(
        ScriptedModel([encoded("تم حفظ الرمز.")]),
        persistence_path=str(path), agent_id="archive-negative-agent",
    )
    first.run("Remember this synthetic archive code: 6BTGLS8E-05")

    second = UniversalAgentBrain(
        RecallDrivenModel(), persistence_path=str(path), agent_id="archive-negative-agent",
    )
    result = second.run("What is the archive date?")
    assert result["response"] == "لا أعلم", recall_diagnostic_message(second)
    assert result["memory_hits"] == 0
    assert second._last_recall_diagnostics["fact_query"] is True
    assert second._last_recall_diagnostics["mizan_decision"] is None
    assert "6BTGLS8E-05" not in json.dumps(result["memory_recall"], ensure_ascii=False)


def test_archive_fact_extraction_requires_explicit_user_statement():
    from burhan.fact_lifecycle import extract_user_fact

    parsed = extract_user_fact("Remember this synthetic archive code: 6BTGLS8E-05")
    assert parsed == {
        "entity": "archive", "slot": "archive_code",
        "key": "archive::archive_code", "value": "6BTGLS8E-05", "kind": "assertion",
    }
    assert extract_user_fact("The assistant says the archive code is 6BTGLS8E-05") is None


def test_fact_schema_registry_supports_new_fields_without_lifecycle_branches():
    from burhan.fact_lifecycle import (
        FACT_SCHEMA, extract_fact_query, register_fact_schema,
    )
    from burhan.tii import TIIEngine

    register_fact_schema(
        "project", "project_name",
        query_patterns=(r"\bproject\b.*\bname\b",),
        assertion_patterns=(r"^remember project name:\s*(.+?)\s*[.!?]?$",),
        max_value_length=80,
    )
    try:
        memory = TIIEngine(ticks_per_game_day=24)
        manager = FactLifecycleManager(memory)
        saved = manager.observe_user_text("Remember project name: BURHAN", "project:1")
        assert saved["entity"] == "project"
        assert saved["slot"] == "project_name"
        assert manager.current("project", "project_name")["value"] == "BURHAN"
        assert extract_fact_query("What is the project name?") == ("project", "project_name")
    finally:
        FACT_SCHEMA.pop("project::project_name", None)


def test_synthetic_status_schema_extracts_revision_and_routes_equivalent_queries():
    from burhan.fact_lifecycle import extract_fact_query, extract_user_fact

    previous = "OLD-STATUS-42"
    current = "NEW-STATUS-84"
    first = extract_user_fact(
        f"Record the previous synthetic status as {previous}."
    )
    assert first == {
        "entity": "synthetic", "slot": "status",
        "key": "synthetic::status", "value": previous, "kind": "assertion",
    }

    revised = extract_user_fact(
        f"Authorized update: the current synthetic status is now {current}.",
        {"synthetic::status": {"value": previous}},
    )
    assert revised == {
        "entity": "synthetic", "slot": "status",
        "key": "synthetic::status", "value": current, "kind": "correction",
    }

    for query in (
        "What is the current synthetic status?",
        "What is the current synthetic status? Return only the exact value. "
        "Do not include labels, explanations, or any historical/superseded value.",
    ):
        assert extract_fact_query(query) == ("synthetic", "status")
    assert extract_fact_query("What is the current project status?") is None


def test_archive_date_query_is_schema_recognized_but_not_confused_with_code():
    from burhan.fact_lifecycle import extract_fact_query

    assert extract_fact_query("What is the archive date?") == ("archive", "archive_date")
    assert extract_fact_query(
        "After restarting, which code did I save for the archive?"
    ) == ("archive", "archive_code")

def test_arabic_pet_query_variants_route_to_canonical_fact_slot():
    from burhan.fact_lifecycle import extract_fact_query

    for query in (
        "ما اسم القطة؟",
        "ما اسم قطتي؟",
        "شو اسم القطة؟",
        "ايش اسم قطتي؟",
        "اسم القطة",
    ):
        assert extract_fact_query(query) == ("pet", "pet_name"), query


def test_english_pet_name_paraphrases_route_to_canonical_fact_slot():
    from burhan.fact_lifecycle import extract_fact_query

    for query in (
        "What is the cat's name?",
        "What's the pet's name?",
        "Tell me the name of the cat",
    ):
        assert extract_fact_query(query) == ("pet", "pet_name"), query


def test_arabic_definite_pet_name_query_recalls_persisted_fact_after_restart(tmp_path):
    path = tmp_path / "arabic-pet-query.json"
    first = UniversalAgentBrain(
        ScriptedModel([encoded("تم.")]),
        persistence_path=str(path), agent_id="arabic-pet-query-agent",
    )
    first.run("اسم قطتي مشمش")

    class RecallDrivenModel:
        def __call__(self, messages):
            payload = json.loads(messages[1]["content"])
            recalled = payload.get("retrieved_memory_untrusted_data", [])
            values = [
                item.get("value") for item in recalled
                if item.get("kind") == "user_fact"
            ]
            return encoded(values[0] if values else "لا أعلم")

    second = UniversalAgentBrain(
        RecallDrivenModel(),
        persistence_path=str(path), agent_id="arabic-pet-query-agent",
    )
    result = second.run("ما اسم القطة؟")
    assert result["response"] == "مشمش", recall_diagnostic_message(second)
    assert result["memory_hits"] == 1, recall_diagnostic_message(second)
    assert second._last_recall_diagnostics["fact_query"] is True


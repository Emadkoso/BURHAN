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


def test_arabic_negation_is_not_a_correction():
    memory = __import__("sentience.tii", fromlist=["TIIEngine"]).TIIEngine(ticks_per_game_day=24)
    manager = FactLifecycleManager(memory)
    manager.observe_user_text("اسم قطتي رعود", "a:1")
    assert manager.observe_user_text("رعود ليس رعد", "a:2") is None
    assert manager.current("pet_name")["value"] == "رعود"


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
    assert result["memory_hits"] >= 1
    assert "رعود" in json.dumps(result["memory_recall"], ensure_ascii=False)
    assert second.memory.working_memory["fact_lifecycle_v1"]["pet_name"]["value"] == "رعود"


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

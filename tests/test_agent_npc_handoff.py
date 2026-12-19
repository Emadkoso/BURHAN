"""Cross-component contract tests for host-mediated Agent -> NPC fact handoff.

These tests validate public fact APIs and provenance boundaries. They do not
claim automatic synchronization or game-engine runtime integration.
"""
import json

from burhan import NPCBrain, UniversalAgentBrain


class ScriptedModel:
    def __call__(self, messages):
        return json.dumps({"response": "Recorded.", "tool_call": None})


def _handoff(agent, npc, turn_id):
    """Copy only an explicit active user fact through the public typed APIs."""
    fact = agent.fact_lifecycle.current("pet_name")
    if fact is None:
        return None
    existing = npc.get_fact(fact["entity"], fact["slot"])
    if existing is None:
        return npc.remember_fact(
            fact["entity"], fact["slot"], fact["value"], turn_id=turn_id,
            source="user_saved_memory", confidence=fact["confidence"],
            evidence_level=fact["evidence_level"],
        )
    if str(existing["value"]) != str(fact["value"]):
        return npc.correct_fact(
            fact["entity"], fact["slot"], fact["value"], turn_id=turn_id,
            source="user_saved_memory", confidence=fact["confidence"],
            evidence_level=fact["evidence_level"],
        )
    return {"status": "unchanged", "value": existing["value"]}


def _brains():
    agent = UniversalAgentBrain(ScriptedModel(), agent_id="handoff-agent")
    npc = NPCBrain(ticks_per_game_day=24, seed=7)
    return agent, npc


def test_explicit_agent_fact_handoff_is_queryable_by_npc():
    agent, npc = _brains()
    agent.run("My cat is called Mishmish")
    result = _handoff(agent, npc, "handoff:1")

    assert result["status"] == "recorded"
    assert npc.get_fact("pet", "pet_name")["value"] == "Mishmish"
    assert npc.query_fact("What is my cat's name?")["value"] == "Mishmish"


def test_agent_correction_supersedes_npc_fact_without_losing_history():
    agent, npc = _brains()
    agent.run("My cat is called Mishmish")
    _handoff(agent, npc, "handoff:1")

    agent.run("My cat's correct name is Luna")
    result = _handoff(agent, npc, "handoff:2")

    assert result["status"] == "recorded"
    current = npc.get_fact("pet", "pet_name")
    assert current["value"] == "Luna"
    assert current["history"][0]["value"] == "Mishmish"
    assert npc.query_fact("What is my pet's name?")["value"] == "Luna"


def test_handed_off_fact_survives_npc_episode_reset():
    agent, npc = _brains()
    agent.run("My cat is called Mishmish")
    _handoff(agent, npc, "handoff:1")

    npc.reset_episode()
    assert npc.get_fact("pet", "pet_name")["value"] == "Mishmish"
    assert npc.query_fact("What is my cat called?")["value"] == "Mishmish"


def test_untrusted_agent_model_output_is_not_handed_off_as_user_fact():
    class HallucinatingModel:
        def __call__(self, messages):
            return json.dumps({
                "response": "Your cat is named Invented.",
                "tool_call": None,
            })

    agent = UniversalAgentBrain(HallucinatingModel(), agent_id="handoff-untrusted")
    npc = NPCBrain(ticks_per_game_day=24)
    agent.run("Hello")
    assert _handoff(agent, npc, "handoff:untrusted") is None
    assert npc.get_fact("pet", "pet_name") is None

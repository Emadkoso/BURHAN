import json

from burhan.entity_identity import EntityIdentityLedger
from burhan.semantic_understanding import UniversalSemanticUnderstanding
from burhan.universal_agent import UniversalAgentBrain


def test_universal_agent_persists_frame_mentions_across_turns_without_auto_linking():
    def parser(text, **kwargs):
        return {
            "entities": [{
                "entity_id": "pet",
                "label": "Mishmish",
                "entity_type": "animal",
            }],
            "intent": {"label": "inform", "confidence": 0.8},
            "confidence": 0.8,
        }

    brain = UniversalAgentBrain(
        lambda messages: json.dumps({"response": "ok", "tool_call": None}),
        semantic_understanding=UniversalSemanticUnderstanding(parser),
    )
    first = brain.run("My cat is called Mishmish")
    first_mention = first["semantic_entity_mentions"][0]["mention_id"]

    assert first["semantic_frame_id"]
    assert first["semantic_identity_error"] is None
    assert first["semantic_entity_mentions"][0]["resolution"]["status"] == "unresolved"

    entity = brain.register_entity("Mishmish", "animal", actor="host")
    brain.link_entity_mention(first_mention, entity["entity_id"], actor="host")

    second = brain.run("Mishmish is my cat")
    second_mention = second["semantic_entity_mentions"][0]["mention_id"]

    assert second["semantic_frame_id"] != first["semantic_frame_id"]
    assert second["semantic_entity_mentions"][0]["resolution"]["status"] == "unresolved"
    brain.link_entity_mention(second_mention, entity["entity_id"], actor="host")
    assert brain.resolve_entity_mention(second_mention)["canonical_entity_id"] == entity["entity_id"]
    assert len(brain.memory.semantic_frame_ledger) == 2

def test_host_identity_changes_survive_agent_restart(tmp_path):
    def parser(text, **kwargs):
        return {
            "entities": [{"entity_id": "person", "label": "Sam", "entity_type": "person"}],
            "intent": {"label": "inform", "confidence": 0.8},
            "confidence": 0.8,
        }

    path = tmp_path / "identity-agent.json"
    model = lambda messages: json.dumps({"response": "ok", "tool_call": None})
    brain = UniversalAgentBrain(
        model, persistence_path=str(path), agent_id="identity-persistence-test",
        semantic_understanding=UniversalSemanticUnderstanding(parser),
    )
    result = brain.run("Sam is here")
    mention_id = result["semantic_entity_mentions"][0]["mention_id"]
    entity = brain.register_entity("Sam", "person", actor="trusted-host")
    brain.link_entity_mention(mention_id, entity["entity_id"], actor="trusted-host")

    restarted = UniversalAgentBrain(
        model, persistence_path=str(path), agent_id="identity-persistence-test",
        semantic_understanding=UniversalSemanticUnderstanding(parser),
    )
    assert restarted.resolve_entity_mention(mention_id)["canonical_entity_id"] == entity["entity_id"]

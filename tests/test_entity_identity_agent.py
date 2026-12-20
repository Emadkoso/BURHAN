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

    entity = brain.entity_identity.register_entity("Mishmish", "animal", actor="host")
    brain.entity_identity.link_mention(first_mention, entity["entity_id"], actor="host")

    second = brain.run("Mishmish is my cat")
    second_mention = second["semantic_entity_mentions"][0]["mention_id"]

    assert second["semantic_frame_id"] != first["semantic_frame_id"]
    assert second["semantic_entity_mentions"][0]["resolution"]["status"] == "unresolved"
    brain.entity_identity.link_mention(second_mention, entity["entity_id"], actor="host")
    assert brain.entity_identity.resolve_mention(second_mention)["canonical_entity_id"] == entity["entity_id"]
    assert len(brain.memory.semantic_frame_ledger) == 2

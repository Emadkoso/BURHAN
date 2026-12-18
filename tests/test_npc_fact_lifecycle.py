import json

import pytest

from burhan import NPCBrain


def make_brain():
    return NPCBrain(ticks_per_game_day=86400, seed=17)


def test_npc_brain_remembers_and_queries_registered_typed_fact():
    brain = make_brain()
    result = brain.remember_fact("archive", "archive_code", "A7BC-42", turn_id="npc:1")

    assert result["status"] == "recorded"
    assert brain.query_fact("What is the archive code?")["value"] == "A7BC-42"


def test_npc_brain_correction_supersedes_old_value_and_keeps_history():
    brain = make_brain()
    brain.remember_fact("archive", "archive_code", "OLD-42", turn_id="npc:1")
    result = brain.correct_fact("archive", "archive_code", "NEW-84", turn_id="npc:2")

    current = brain.get_fact("archive", "archive_code")
    assert result["status"] == "recorded"
    assert current["value"] == "NEW-84"
    assert current["history"][0]["value"] == "OLD-42"
    assert current["history"][0]["status"] == "SUPERSEDED"


def test_npc_brain_conflicting_assertion_does_not_overwrite():
    brain = make_brain()
    brain.remember_fact("archive", "archive_code", "OLD-42", turn_id="npc:1")
    result = brain.remember_fact("archive", "archive_code", "NEW-84", turn_id="npc:2")

    assert result["status"] == "conflict_unconfirmed"
    assert brain.get_fact("archive", "archive_code")["value"] == "OLD-42"


def test_npc_brain_fact_survives_checkpoint_restore_and_episode_reset():
    brain = make_brain()
    brain.remember_fact("archive", "archive_code", "PERSIST-99", turn_id="npc:1")

    restored = NPCBrain.from_dict(json.loads(json.dumps(brain.to_dict())))
    assert restored.query_fact("What is the archive code?")["value"] == "PERSIST-99"

    restored.reset_episode()
    assert restored.get_fact("archive", "archive_code")["value"] == "PERSIST-99"


def test_npc_brain_unknown_registered_slot_does_not_leak_other_slot():
    brain = make_brain()
    brain.remember_fact("archive", "archive_code", "CODE-123", turn_id="npc:1")

    assert brain.query_fact("What is the archive date?") is None


def test_npc_brain_text_extraction_is_explicit_and_schema_driven():
    brain = make_brain()
    result = brain.observe_fact_text("Remember this synthetic archive code: TXT-123", turn_id="npc:1")

    assert result["value"] == "TXT-123"
    assert brain.query_fact("What is the archive code?")["value"] == "TXT-123"


def test_npc_brain_rejects_untrusted_fact_sources():
    brain = make_brain()
    with pytest.raises(ValueError, match="untrusted source"):
        brain.remember_fact(
            "archive", "archive_code", "BAD-123",
            turn_id="npc:1", source="model_output",
        )

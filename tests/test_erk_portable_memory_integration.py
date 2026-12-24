import json

from burhan import PortableMemorySDK


def test_erk_direct_fact_is_injected_into_gemini_model_messages(tmp_path):
    captured = []

    def fake_model(messages):
        user_message = next(item for item in messages if item.get("role") == "user")
        captured.append(json.loads(user_message["content"]))
        return json.dumps({"response": "ok", "tool_call": None})

    sdk = PortableMemorySDK(
        fake_model,
        agent_id="erk-gemini-integration-test",
        storage_path=str(tmp_path / "memory.json"),
    )
    sdk.remember(
        "burhan", "persistence_test", "KNOWN-PERSISTENCE-VALUE",
        source="user_saved_memory", confidence=0.95,
    )

    queries = (
        "What is the saved persistence_test value for burhan?",
        "ما قيمة persistence_test التي حفظتها لـ burhan؟",
    )
    for query in queries:
        result = sdk.run(query)
        payload = captured[-1]
        assert payload["epistemic_retrieval_untrusted_data"]["status"] == "FOUND"
        assert payload["epistemic_retrieval_untrusted_data"]["payload_included"] is True
        assert payload["retrieved_memory_untrusted_data"][0]["value"] == "KNOWN-PERSISTENCE-VALUE"
        assert result["epistemic_retrieval"]["al_mizan_accept"] is True
        assert result["memory_hits"] == 1

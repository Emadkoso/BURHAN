"""Offline tests for cross-provider persistent-memory switching."""
import json

from benchmarks.agent_brain_model_switch_acceptance import (
    ARCHIVE_CODE,
    SYNTHETIC_REFERENCE,
    run_acceptance,
)


class MemoryAwareFakeModel:
    def __init__(self, provider):
        self.provider = provider
        self.model = provider + "-fake"
        self.response_history = []

    def __call__(self, messages):
        serialized = json.dumps(messages, ensure_ascii=False)
        if "What is the archive code?" in serialized:
            answer = ARCHIVE_CODE if ARCHIVE_CODE in serialized else "UNKNOWN"
        elif "What is the synthetic reference?" in serialized:
            answer = SYNTHETIC_REFERENCE if SYNTHETIC_REFERENCE in serialized else "UNKNOWN"
        else:
            answer = "Acknowledged."
        return json.dumps({"response": answer, "tool_call": None})


def test_cerebras_gemini_switch_keeps_same_persisted_tii_state(tmp_path):
    cerebras = MemoryAwareFakeModel("cerebras")
    gemini = MemoryAwareFakeModel("gemini")

    report = run_acceptance(
        cerebras,
        gemini,
        str(tmp_path / "shared-tii-state.json"),
    )

    assert report["evaluation_mode"] == "offline_fake_adapter"
    assert report["same_persistent_store"] is True
    assert report["runtime_recreated_between_phases"] is True
    assert report["completed_phases"] == 5
    assert report["successes"] == 5
    assert report["passed"] is True
    assert [row["provider"] for row in report["rows"]] == [
        "cerebras", "gemini", "gemini", "cerebras", "gemini"
    ]
    assert all(row["memory_hits"] > 0 for row in report["rows"] if "recall" in row["phase"])

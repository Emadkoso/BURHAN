import json
from pathlib import Path


def test_agent_brain_v4_spec_is_balanced_and_not_marked_live_ready():
    path = Path(__file__).parents[1] / "benchmarks" / "agent_brain_v4_spec.json"
    spec = json.loads(path.read_text(encoding="utf-8"))
    dimensions = spec["dimensions"]

    assert spec["version"] == "4.0-design"
    assert spec["status"] == "design_freeze_candidate_not_live_runnable"
    assert spec["scenario_families"] == 60
    assert len(dimensions) == 6
    assert sum(item["count"] for item in dimensions) == 60
    assert all(item["count"] == 10 for item in dimensions)
    assert len({item["id"] for item in dimensions}) == 6
    assert spec["conditions"] == ["agent_brain", "raw_model_baseline"]
    assert spec["default_repetitions"] == 1
    assert spec["max_repetitions"] == 3
    assert spec["default_live_calls_authorized"] is False
    assert spec["live_execution_ready"] is False
    assert "never_in_prompt" in spec["answer_key"]

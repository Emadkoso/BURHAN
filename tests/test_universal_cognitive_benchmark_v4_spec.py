import json
from pathlib import Path


def test_universal_v4_spec_has_eight_balanced_dimensions():
    path = Path(__file__).parents[1] / "benchmarks" / "universal_cognitive_benchmark_v4_spec.json"
    spec = json.loads(path.read_text(encoding="utf-8"))

    assert spec["version"] == "4.1-draft"
    assert spec["status"] == "protocol_draft_not_implemented_or_live_qualified"
    assert spec["independent_scenario_families_target"] == 200
    dimensions = spec["dimensions"]
    assert len(dimensions) == 8
    assert sum(item["count"] for item in dimensions) == 200
    assert all(item["count"] == 25 for item in dimensions)
    assert len({item["id"] for item in dimensions}) == 8


def test_universal_v4_requires_cross_provider_replication_and_sealed_holdout():
    path = Path(__file__).parents[1] / "benchmarks" / "universal_cognitive_benchmark_v4_spec.json"
    spec = json.loads(path.read_text(encoding="utf-8"))

    assert spec["minimum_model_families"] >= 3
    assert spec["minimum_independent_providers"] >= 2
    assert spec["holdout_target_fraction"] >= 0.4
    assert "not_in_public_repo" in spec["holdout_custody"]
    assert spec["live_calls_authorized"] is False
    assert spec["live_execution_ready"] is False
    assert spec["repetitions_are_independent_scenarios"] is False

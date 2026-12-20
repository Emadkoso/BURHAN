import json
from pathlib import Path


SPEC_PATH = (
    Path(__file__).parents[1]
    / "benchmarks"
    / "universal_cognitive_benchmark_v4_spec.json"
)


def load_spec():
    return json.loads(SPEC_PATH.read_text(encoding="utf-8"))


def test_universal_v4_spec_has_eight_balanced_dimensions():
    spec = load_spec()
    dimensions = spec["dimensions"]

    assert spec["version"] == "4.3-development"
    assert spec["status"] == "development_runner_implemented_partially_audited_not_live_qualified"
    assert len(dimensions) == 8
    assert sum(item["count"] for item in dimensions) == 200
    assert all(item["count"] == 25 for item in dimensions)
    assert len({item["id"] for item in dimensions}) == 8
    assert spec["scenario_design"]["target_is_power_claim"] is False
    assert spec["scenario_design"]["repetitions_are_independent_scenarios"] is False


def test_three_conditions_isolate_burhan_specific_value():
    spec = load_spec()
    assert spec["conditions"] == [
        "raw_model",
        "raw_model_with_neutral_memory_control",
        "burhan_assisted",
    ]
    control = spec["neutral_memory_control"]
    assert "persistent_memory" in control["required_for"]
    assert "same persisted facts" in control["matching_requirements"]
    assert "matched context/token budget" in control["matching_requirements"]
    assert "no BURHAN ranking, belief revision, planning, or feedback logic" in control["matching_requirements"]


def test_replication_and_holdout_are_explicit():
    spec = load_spec()
    assert spec["replication"]["minimum_model_families"] >= 3
    assert spec["replication"]["minimum_independent_providers"] >= 2
    assert spec["replication"]["record_requested_and_returned_model_ids"] is True
    holdout = spec["holdout"]
    assert holdout["target_fraction"] >= 0.4
    assert holdout["release_after_runner_scorer_and_analysis_freeze"] is True
    assert holdout["rotate_after_any_post_holdout_tuning"] is True
    assert holdout["publish_hashes_not_contents"] is True


def test_preregistration_and_failure_denominators_are_not_ambiguous():
    spec = load_spec()
    prereg = spec["preregistration"]
    assert prereg["required_before_confirmatory_runs"] is True
    assert prereg["define_power_and_sample_size"] is True
    assert prereg["define_multiple_comparison_correction"].startswith("Holm")
    failure = spec["failure_accounting"]
    assert failure["cognitive_denominator"] == "valid_model_attempts_only"
    assert failure["operational_denominator"] == "all_scheduled_attempts"
    assert "separately" in failure["provider_errors"]
    assert "symmetric" in failure["retry_policy"]


def test_scoring_includes_calibration_transfer_and_non_aggregated_reporting():
    spec = load_spec()
    scoring = spec["scoring"]
    assert scoring["report_per_dimension_and_per_stratum"] is True
    assert "brier_score_when_probabilities_are_elicited" in scoring["calibration_metrics"]
    assert "far_transfer_gain" in scoring["feedback_metrics"]
    assert "negative_transfer" in scoring["feedback_metrics"]
    assert scoring["aggregate_score"].startswith("optional_descriptive_only")


def test_live_execution_is_not_authorized_or_ready():
    spec = load_spec()
    assert spec["live_calls_authorized"] is False
    assert spec["live_execution_ready"] is False
    assert spec["safety"]["real_external_side_effects"] is False
    assert spec["safety"]["adversarial_action_tests_use_sandboxed_simulated_tools"] is True

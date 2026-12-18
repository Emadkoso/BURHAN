from pathlib import Path

from sentience.truth.evaluation.week5 import (
    SEED,
    generate_cases,
    run,
)


def test_generator_is_reproducible_and_balanced():
    first = generate_cases(SEED)
    second = generate_cases(SEED)
    assert first == second
    assert len(first) == 1500
    for domain in ("npc", "agent", "robot"):
        balanced = [c for c in first if c["domain"] == domain and c["cohort"] == "balanced_50_50"]
        realistic = [c for c in first if c["domain"] == domain and c["cohort"] == "prevalence_70_30"]
        assert len(balanced) == 400
        assert len(realistic) == 100
        assert sum(c["adapter_error"] for c in balanced) == 20
        assert sum(c["adapter_error"] for c in realistic) == 5
        assert sum(c["ground_truth"] == "TRUE" for c in balanced) == 200
        assert sum(c["ground_truth"] == "FALSE" for c in balanced) == 200
        assert sum(c["ground_truth"] == "TRUE" for c in realistic) == 70
        assert sum(c["ground_truth"] == "FALSE" for c in realistic) == 30
    for cohort in ("balanced_50_50", "prevalence_70_30"):
        robot = [c for c in first if c["domain"] == "robot" and c["cohort"] == cohort]
        assert sum(c["robot_conflict"] for c in robot) == (80 if cohort == "balanced_50_50" else 20)


def test_runner_writes_case_results_hash_and_sensitivity_outputs(tmp_path: Path):
    report = run(tmp_path)
    assert report["case_count"] == 1500
    assert report["metrics"]["npc"]["balanced_50_50"]["confidence_floor_0.75"]["coverage_wilson_95"] is not None
    assert report["acceptance_gates_balanced_baseline"]["npc"]["confidence_bound_pass"] in (True, False)
    assert len(report["dataset_sha256"]) == 64
    assert (tmp_path / "week5_cases.jsonl").exists()
    assert (tmp_path / "week5_results.jsonl").exists()
    assert (tmp_path / "week5_metrics.json").exists()
    assert (tmp_path / "coverage_precision.svg").exists()
    assert (tmp_path / "dataset_sha256.txt").exists()
    assert set(report["metrics"]) == {"npc", "agent", "robot"}

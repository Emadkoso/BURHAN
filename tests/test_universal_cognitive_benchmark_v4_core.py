import sys
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))

from benchmarks.universal_cognitive_benchmark_v4 import (
    CONDITIONS, DIMENSIONS, Execution, generate_tasks, run_suite,
)

class FixtureExecutor:
    live_provider_calls = 0
    evidence_class = "offline_contract_fixture_not_model_evidence"

    def execute(self, task, condition, seed):
        # Fixture verifies the common scheduler/scorer contract, not cognition.
        return Execution(
            answer=task.expected_answer,
            tool_events=task.required_tool_events,
            metadata={
                "condition": condition, "fixture": True,
                "feedback_verified": True, "near_transfer_ok": True,
                "far_transfer_ok": True, "goal_continuity_ok": True,
            },
        )

def test_universal_task_catalog_has_eight_dimensions_and_200_families():
    tasks = generate_tasks(seed=7)
    assert len(DIMENSIONS) == 8
    assert len(tasks) == 200
    assert len({task.family_id for task in tasks}) == 200
    assert {task.dimension for task in tasks} == set(DIMENSIONS)

def test_all_three_conditions_use_same_plan_and_shared_scorer():
    tasks = generate_tasks(seed=7, per_dimension=2)
    report = run_suite(FixtureExecutor(), tasks, seed=9, repetitions=2)
    assert report["scheduled_executions"] == len(tasks) * 3 * 2
    assert report["conditions"] == list(CONDITIONS)
    assert report["scoring_core"] == "shared"
    assert all(row["success"] for row in report["rows"])
    assert report["live_provider_calls"] == 0
    for dimension in DIMENSIONS:
        assert set(report["summary"][dimension]) == set(CONDITIONS)

def test_full_200_family_offline_schedule_produces_600_scored_rows():
    # Deterministic fixture execution validates schedule/scorer completeness only;
    # it is not model evidence and makes no provider calls.
    tasks = generate_tasks(seed=20261220, per_dimension=25)
    report = run_suite(FixtureExecutor(), tasks, seed=20261220, repetitions=1)

    assert report["task_count"] == 200
    assert report["scheduled_executions"] == 600
    assert len(report["rows"]) == 600
    assert report["live_provider_calls"] == 0
    assert all(row["success"] for row in report["rows"])
    for dimension in DIMENSIONS:
        for condition in CONDITIONS:
            summary = report["summary"][dimension][condition]
            assert summary["scheduled"] == 25
            assert summary["valid_model_attempts"] == 25
            assert summary["operational_errors"] == 0


def test_missing_or_wrong_answer_fails_identically_for_every_condition():
    class WrongExecutor:
        def execute(self, task, condition, seed):
            return Execution(answer="WRONG")
    tasks = generate_tasks(seed=11, per_dimension=1)
    report = run_suite(WrongExecutor(), tasks, seed=3)
    assert len(report["rows"]) == len(tasks) * 3
    assert not any(row["success"] for row in report["rows"])
    assert all(not row["answer_match"] for row in report["rows"])

def test_executor_errors_remain_in_operational_denominator():
    class ErrorExecutor:
        def execute(self, task, condition, seed):
            raise RuntimeError("fixture failure")
    report = run_suite(ErrorExecutor(), generate_tasks(seed=2, per_dimension=1))
    for dimension in DIMENSIONS:
        for condition in CONDITIONS:
            item = report["summary"][dimension][condition]
            assert item["scheduled"] == 1
            assert item["valid_model_attempts"] == 0
            assert item["operational_errors"] == 1
            assert item["cognitive_success_rate"] is None

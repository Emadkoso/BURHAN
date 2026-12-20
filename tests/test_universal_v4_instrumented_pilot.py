from benchmarks.universal_cognitive_benchmark_v4 import generate_tasks
from benchmarks.universal_cognitive_benchmark_v4_instrumented_live import (
    select_tasks_by_dimension,
)
from benchmarks.universal_cognitive_benchmark_v4_live import estimate_live_budget


def test_dimension_selection_creates_one_dimension_pilot_with_bounded_request_ceiling():
    tasks = generate_tasks(seed=20261218, per_dimension=1)
    pilot = select_tasks_by_dimension(tasks, ["persistent_memory"])

    assert len(pilot) == 1
    assert {task.dimension for task in pilot} == {"persistent_memory"}

    requests, _ = estimate_live_budget(pilot, repetitions=1, max_output_tokens=128)
    assert requests == 15
    assert requests < 50


def test_dimension_selection_preserves_all_dimensions_when_unspecified():
    tasks = generate_tasks(seed=7, per_dimension=1)
    assert select_tasks_by_dimension(tasks) == tasks


def test_dimension_selection_fails_closed_for_unknown_selection():
    tasks = generate_tasks(seed=7, per_dimension=1)
    try:
        select_tasks_by_dimension(tasks, ["not-a-real-dimension"])
    except ValueError as exc:
        assert "no tasks" in str(exc)
    else:
        raise AssertionError("empty pilot selection must fail closed")

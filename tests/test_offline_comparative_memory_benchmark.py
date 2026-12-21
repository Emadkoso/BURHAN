"""Regression checks for the deterministic offline comparison benchmark."""
from scripts.offline_comparative_memory_benchmark import (
    CATEGORIES, PER_CATEGORY, SEED, SYSTEMS, generate_cases, run_benchmark, wilson_interval,
)


def test_seeded_suite_contains_fifty_cases_and_ten_per_category():
    cases = generate_cases(SEED)
    assert len(cases) == 50
    assert all(sum(c["category"] == category for c in cases) == 10 for category in CATEGORIES)


def test_wilson_interval_is_bounded():
    assert wilson_interval(0, 0) == [0.0, 0.0]
    low, high = wilson_interval(7, 10)
    assert 0.0 <= low <= 0.7 <= high <= 1.0


def test_benchmark_reports_each_system_and_category_and_is_byte_stable():
    report = run_benchmark()
    assert report["generated_cases"] == 50
    assert report["cases_per_category"] == PER_CATEGORY
    assert report["systems"] == list(SYSTEMS)
    assert report["byte_for_byte_repeatability"] is True
    assert report["reload_cases_checked"] == 50
    for system in SYSTEMS:
        assert set(report["summary"][system]) == set(CATEGORIES)
        for category in CATEGORIES:
            assert report["summary"][system][category]["total"] == 10
            assert len(report["summary"][system][category]["wilson_95"]) == 2


def test_model_hallucination_is_not_promoted_to_verified_memory():
    report = run_benchmark()
    assert report["hallucination_control"]["passed"] is True
    assert report["hallucination_control"]["actual"]["fabricated_value_stored"] is False

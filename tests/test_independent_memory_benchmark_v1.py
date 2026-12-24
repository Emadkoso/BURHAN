import pytest

from benchmarks.independent_v1.runner import (
    CASES_PER_CATEGORY, CATEGORIES, SEED, SYSTEMS, make_dataset,
    run_benchmark, wilson,
)


@pytest.fixture(scope="module")
def benchmark_report():
    return run_benchmark()


def test_dataset_is_balanced_and_reproducible():
    first = make_dataset(SEED)
    second = make_dataset(SEED)
    assert first == second
    assert len(first) == CASES_PER_CATEGORY * len(CATEGORIES)
    for category in CATEGORIES:
        assert sum(row["category"] == category for row in first) == CASES_PER_CATEGORY


def test_wilson_interval_is_bounded():
    assert wilson(0, 0) == [0.0, 0.0]
    low, high = wilson(7, 10)
    assert 0.0 <= low <= 0.7 <= high <= 1.0


def test_independent_benchmark_runs_all_systems_and_cases(benchmark_report):
    report = benchmark_report
    assert report["case_count"] == 160
    assert report["systems"] == list(SYSTEMS)
    assert len(report["dataset_sha256"]) == 64
    assert len(report["report_sha256"]) == 64
    for system in SYSTEMS:
        assert len(report["case_results"][system]) == 160
        for metric in (
            "active_value_correct", "history_count_correct",
            "conflict_detection_correct", "reload_ok",
        ):
            expected_total = 160 if metric != "reload_ok" or system in ("burhan_tii", "sqlite_event_store") else 0
            assert report["summary"][system][metric]["total"] == expected_total


def test_burhan_and_independent_sqlite_reference_match_expected_state(benchmark_report):
    report = benchmark_report
    for metric in (
        "active_value_correct", "history_count_correct",
        "conflict_detection_correct", "reload_ok",
    ):
        assert (
            report["summary"]["burhan_tii"][metric]["successes"]
            == report["summary"]["sqlite_event_store"][metric]["successes"]
        )
    for system in ("burhan_tii", "sqlite_event_store"):
        for metric in (
            "active_value_correct", "history_count_correct",
            "conflict_detection_correct", "reload_ok",
        ):
            assert report["summary"][system][metric]["successes"] == 160
    assert report["summary"]["burhan_tii"]["reload_ok"]["successes"] == 160
    assert report["summary"]["raw_transcript"]["reload_ok"]["total"] == 0
    assert report["summary"]["bm25_recency"]["reload_ok"]["total"] == 0


def test_benchmark_discloses_what_it_does_not_prove(benchmark_report):
    report = benchmark_report
    assert report["design"]["model_calls"] == 0
    assert report["design"]["paid_api_calls"] == 0
    assert any("not a foundation-model reasoning benchmark" in item
               for item in report["limitations"])

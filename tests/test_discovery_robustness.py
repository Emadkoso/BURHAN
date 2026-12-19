import math

from benchmarks.discovery_robustness import build_observations, run


def test_noise_and_outlier_benchmark_is_deterministic_and_reports_all_regimes():
    first = run(repetitions=3, seed=24680)
    second = run(repetitions=3, seed=24680)

    assert first == second
    assert len(first["results"]) == 8
    assert [item["regime"] for item in first["results"]] == [
        "clean", "gaussian_noise_1pct", "gaussian_noise_5pct",
        "outliers_1pct", "outliers_5pct", "outliers_10pct",
        "outliers_20pct", "noise_5pct_plus_outliers_5pct",
    ]
    for item in first["results"]:
        assert math.isfinite(item["median_normalized_clean_function_rmse"])
        assert math.isfinite(item["median_observed_holdout_r2"])
        assert 0.0 <= item["validation_rate"] <= 1.0
        assert 0.0 <= item["exact_true_term_set_recovery_rate"] <= 1.0
        assert item["median_false_terms_selected"] >= 0
        assert item["median_true_terms_missed"] >= 0
        huber = item["huber_irls"]
        assert math.isfinite(huber["median_normalized_clean_function_rmse"])
        assert 0.0 <= huber["validation_rate"] <= 1.0
        assert 0.0 <= huber["exact_true_term_set_recovery_rate"] <= 1.0
        assert huber["median_false_terms_selected"] >= 0
        assert huber["median_true_terms_missed"] >= 0


def test_clean_case_recovers_the_hidden_cubic_function():
    report = run(repetitions=3, seed=13579)
    clean = report["results"][0]
    assert clean["median_normalized_clean_function_rmse"] < 1e-6
    assert clean["validation_rate"] == 1.0


def test_noise_and_outlier_generators_are_seeded_and_separate():
    assert build_observations(42, 0.05, 0.05) == build_observations(42, 0.05, 0.05)
    assert build_observations(42, 0.05, 0.05) != build_observations(43, 0.05, 0.05)



def test_huber_irls_is_an_explicit_optional_fit_method():
    from burhan.discovery import SymbolicLawDiscovery

    clean_rows = build_observations(9876, 0.0, 0.0)
    ordinary = SymbolicLawDiscovery(max_degree=3, fit_method="ols").discover(
        clean_rows, "y", ["x"])
    robust = SymbolicLawDiscovery(max_degree=3, fit_method="huber").discover(
        clean_rows, "y", ["x"])

    assert ordinary.fit_method == "ols"
    assert robust.fit_method == "huber"
    assert robust.test_mse < 1e-10
    assert robust.test_r2 > 0.999999

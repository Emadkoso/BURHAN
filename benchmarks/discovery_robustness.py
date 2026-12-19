"""Noise/outlier stress benchmark for BURHAN Discovery Core.

The default run uses only the Python standard library plus BURHAN. An optional
--with-gplearn run compares one matching train/holdout split per regime with
the established gplearn symbolic-regression implementation, when installed.
This is a diagnostic benchmark, not a universal robustness claim.
"""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path
from typing import Dict, List, Optional

from burhan.discovery import SymbolicLawDiscovery, _stable_partition


def _median(values):
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2.0


def truth(x: float) -> float:
    return 1.2 - 0.8 * x + 0.35 * x ** 2 - 0.04 * x ** 3


def _signal_scale() -> float:
    values = [truth(-3.0 + 6.0 * i / 160.0) for i in range(161)]
    mean = sum(values) / len(values)
    return (sum((value - mean) ** 2 for value in values) / len(values)) ** 0.5


def build_observations(seed: int, noise_fraction: float,
                       outlier_fraction: float) -> List[Dict[str, float]]:
    if not 0.0 <= noise_fraction <= 1.0:
        raise ValueError("noise_fraction must be between 0 and 1")
    if not 0.0 <= outlier_fraction < 1.0:
        raise ValueError("outlier_fraction must be between 0 and 1")
    rng = random.Random(seed)
    scale = _signal_scale()
    xs = [-3.0 + 6.0 * i / 160.0 for i in range(161)]
    rng.shuffle(xs)
    rows = []
    for x in xs:
        y = truth(x) + rng.gauss(0.0, noise_fraction * scale)
        if rng.random() < outlier_fraction:
            y += rng.choice((-1.0, 1.0)) * 10.0 * scale
        rows.append({"x": x, "y": y})
    return rows


def _normalized_prediction_rmse(model, grid) -> float:
    scale = _signal_scale()
    errors = [(model.predict_one({"x": x}) - truth(x)) ** 2 for x in grid]
    return (sum(errors) / len(errors)) ** 0.5 / scale


def _gplearn_comparison(rows, grid, seed: int):
    try:
        from gplearn.genetic import SymbolicRegressor
    except ImportError:
        return {"status": "not_installed", "algorithm": "gplearn.SymbolicRegressor"}

    try:
        import numpy as np
        from gplearn import __version__ as gplearn_version
    except ImportError:
        return {"status": "missing_dependency", "algorithm": "gplearn.SymbolicRegressor"}

    train, test = _stable_partition(rows, 5)
    estimator = SymbolicRegressor(
        population_size=300,
        generations=12,
        tournament_size=20,
        stopping_criteria=0.0,
        const_range=(-5.0, 5.0),
        init_depth=(2, 5),
        function_set=("add", "sub", "mul"),
        metric="rmse",
        parsimony_coefficient=0.001,
        p_crossover=0.7,
        p_subtree_mutation=0.1,
        p_hoist_mutation=0.05,
        p_point_mutation=0.1,
        max_samples=1.0,
        verbose=0,
        random_state=seed,
        n_jobs=1,
    )
    try:
        estimator.fit(
            np.asarray([[row["x"]] for row in train]),
            np.asarray([row["y"] for row in train]),
        )
    except Exception as exc:
        return {"status": "runtime_error", "algorithm": "gplearn.SymbolicRegressor",
                "error_type": type(exc).__name__, "message": str(exc)[:300]}
    test_x = np.asarray([[row["x"]] for row in test])
    test_y = np.asarray([row["y"] for row in test])
    holdout_rmse = float(np.mean((estimator.predict(test_x) - test_y) ** 2) ** 0.5)
    grid_x = np.asarray([[x] for x in grid])
    predictions = estimator.predict(grid_x)
    normalized_rmse = (float(np.mean((predictions - np.asarray([truth(x) for x in grid])) ** 2)) ** 0.5) / _signal_scale()
    return {
        "status": "completed",
        "algorithm": "gplearn.SymbolicRegressor",
        "version": gplearn_version,
        "expression": str(estimator._program),
        "holdout_rmse_observed_scale": holdout_rmse,
        "normalized_clean_function_rmse": normalized_rmse,
        "train_rows": len(train),
        "holdout_rows": len(test),
        "configuration": {
            "population_size": 300, "generations": 12,
            "function_set": ["add", "sub", "mul"], "random_state": seed,
        },
    }


def run(repetitions: int = 20, seed: int = 20261219,
        include_gplearn: bool = False):
    if repetitions < 3:
        raise ValueError("repetitions must be at least 3")
    regimes = [
        ("clean", 0.0, 0.0),
        ("gaussian_noise_1pct", 0.01, 0.0),
        ("gaussian_noise_5pct", 0.05, 0.0),
        ("outliers_1pct", 0.0, 0.01),
        ("outliers_5pct", 0.0, 0.05),
        ("outliers_10pct", 0.0, 0.10),
        ("outliers_20pct", 0.0, 0.20),
        ("noise_5pct_plus_outliers_5pct", 0.05, 0.05),
    ]
    grid = [-3.0 + 6.0 * i / 240.0 for i in range(241)]
    engine = SymbolicLawDiscovery(max_degree=3, max_terms=4, min_test_r2=0.90)
    huber_engine = SymbolicLawDiscovery(max_degree=3, max_terms=4, min_test_r2=0.90, fit_method="huber")
    results = []
    for regime_index, (name, noise, outlier_rate) in enumerate(regimes):
        errors, r2_values, validation, term_counts = [], [], [], []
        exact_term_recovery, false_terms, missed_terms = [], [], []
        huber_errors, huber_r2_values, huber_validation = [], [], []
        huber_term_recovery, huber_false_terms, huber_missed_terms = [], [], []
        gplearn_errors, gplearn_holdout_errors, gplearn_expressions = [], [], []
        gplearn_statuses = []
        for repetition in range(repetitions):
            case_seed = seed + regime_index * 10000 + repetition
            rows = build_observations(case_seed, noise, outlier_rate)
            model = engine.discover(rows, "y", ["x"])
            errors.append(_normalized_prediction_rmse(model, grid))
            r2_values.append(model.test_r2)
            validation.append(bool(model.validated))
            term_counts.append(len(model.terms))
            selected_terms = {term.label for term in model.terms}
            expected_terms = {"x", "x^2", "x^3"}
            exact_term_recovery.append(selected_terms == expected_terms)
            false_terms.append(len(selected_terms - expected_terms))
            missed_terms.append(len(expected_terms - selected_terms))
            huber_model = huber_engine.discover(rows, "y", ["x"])
            huber_errors.append(_normalized_prediction_rmse(huber_model, grid))
            huber_r2_values.append(huber_model.test_r2)
            huber_validation.append(bool(huber_model.validated))
            huber_selected = {term.label for term in huber_model.terms}
            huber_term_recovery.append(huber_selected == expected_terms)
            huber_false_terms.append(len(huber_selected - expected_terms))
            huber_missed_terms.append(len(expected_terms - huber_selected))
            if include_gplearn:
                comparison = _gplearn_comparison(rows, grid, case_seed)
                gplearn_statuses.append(comparison.get("status"))
                if comparison.get("status") == "completed":
                    gplearn_errors.append(comparison["normalized_clean_function_rmse"])
                    gplearn_holdout_errors.append(comparison["holdout_rmse_observed_scale"])
                    gplearn_expressions.append(comparison["expression"])
        results.append({
            "regime": name,
            "noise_sigma_fraction_of_signal_std": noise,
            "outlier_fraction": outlier_rate,
            "repetitions": repetitions,
            "median_normalized_clean_function_rmse": _median(errors),
            "p90_normalized_clean_function_rmse": sorted(errors)[max(0, int(0.9 * (len(errors) - 1)))],
            "median_observed_holdout_r2": _median(r2_values),
            "validation_rate": sum(validation) / len(validation),
            "median_terms_selected": _median(term_counts),
            "exact_true_term_set_recovery_rate": sum(exact_term_recovery) / len(exact_term_recovery),
            "median_false_terms_selected": _median(false_terms),
            "median_true_terms_missed": _median(missed_terms),
            "huber_irls": {
                "median_normalized_clean_function_rmse": _median(huber_errors),
                "p90_normalized_clean_function_rmse": sorted(huber_errors)[max(0, int(0.9 * (len(huber_errors) - 1)))],
                "median_observed_holdout_r2": _median(huber_r2_values),
                "validation_rate": sum(huber_validation) / len(huber_validation),
                "exact_true_term_set_recovery_rate": sum(huber_term_recovery) / len(huber_term_recovery),
                "median_false_terms_selected": _median(huber_false_terms),
                "median_true_terms_missed": _median(huber_missed_terms),
            },
            "gplearn_comparison": ({
                "status": "completed" if len(gplearn_errors) == repetitions else "partial_or_unavailable",
                "successful_repetitions": len(gplearn_errors),
                "median_normalized_clean_function_rmse": _median(gplearn_errors) if gplearn_errors else None,
                "median_holdout_rmse_observed_scale": _median(gplearn_holdout_errors) if gplearn_holdout_errors else None,
                "expressions": gplearn_expressions,
                "statuses": gplearn_statuses,
            } if include_gplearn else None),
        })
    clean_error = results[0]["median_normalized_clean_function_rmse"]
    for item in results:
        item["excess_normalized_rmse_vs_clean"] = max(
            0.0, item["median_normalized_clean_function_rmse"] - clean_error
        )
    return {
        "benchmark": "BURHAN Discovery Core noise and outlier robustness v1",
        "seed": seed,
        "repetitions_per_regime": repetitions,
        "true_equation": "y = 1.2 - 0.8*x + 0.35*x^2 - 0.04*x^3",
        "evaluation": "normalized prediction RMSE on a clean dense grid; observed holdout R2 and validation rate",
        "results": results,
        "limitations": [
            "one-dimensional cubic polynomial ground truth only",
            "synthetic evenly spaced inputs; not representative of all experimental designs",
            "outliers are target-only gross additive corruptions at a fixed amplitude",
            "the default BURHAN estimator remains ordinary least squares; optional Huber IRLS is an experimental alternative evaluated separately",
            "gplearn uses the same number of deterministic seeds and the same train/holdout partitions, but a distinct stochastic search budget and model grammar",
            "no causal identification, physical-system validation, or universal robustness claim",
        ],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    parser.add_argument("--repetitions", type=int, default=20)
    parser.add_argument("--seed", type=int, default=20261219)
    parser.add_argument("--with-gplearn", action="store_true")
    args = parser.parse_args()
    report = run(args.repetitions, args.seed, args.with_gplearn)
    rendered = json.dumps(report, indent=2, sort_keys=True)
    print(rendered)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")

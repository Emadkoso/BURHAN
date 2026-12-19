"""Compare disagreement-based experiment selection with random and boundary baselines.

Synthetic, noiseless ground-truth equations are measured with seeded Gaussian
noise. Each trial receives one measurement and selects the closer of two
competing hypotheses. This is a controlled design benchmark, not evidence of
real-world causal discovery or calibrated uncertainty.
"""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path
from typing import Dict, List, Tuple

from burhan.discovery import DiscoveredLaw, LawTerm
from burhan.experiment_selection import recommend_discriminating_experiments


def _law(terms: Tuple[LawTerm, ...], coefficients: Tuple[float, ...]) -> DiscoveredLaw:
    return DiscoveredLaw(
        target="y", variables=("x",), terms=terms, coefficients=coefficients,
        train_mse=0.0, test_mse=0.0, baseline_test_mse=1.0, test_r2=1.0,
        train_rows=80, test_rows=20, validated=True, expression="synthetic hypothesis",
    )


def _cases():
    x = LawTerm((("x", 1),))
    x2 = LawTerm((("x", 2),))
    x3 = LawTerm((("x", 3),))
    return [
        ("linear_vs_cubic_hump", _law((x,), (0.0, 1.0)),
         _law((x2, x3), (0.0, 2.0, -1.0))),
        ("quadratic_vs_cubic_hump", _law((x2,), (0.0, 1.0)),
         _law((x2, x3), (0.0, -1.0, 2.0))),
        ("descending_vs_cubic_hump", _law((x,), (1.0, -1.0)),
         _law((x2, x3), (1.0, -2.0, 1.0))),
    ]


def _classify(models, x_value: float, truth_index: int, noise: float) -> bool:
    observed = models[truth_index].predict_one({"x": x_value}) + noise
    errors = [abs(observed - model.predict_one({"x": x_value})) for model in models]
    return errors.index(min(errors)) == truth_index


def run(repetitions: int = 500, noise_sigma: float = 0.02, seed: int = 20261219):
    if repetitions < 20:
        raise ValueError("repetitions must be at least 20")
    if noise_sigma < 0:
        raise ValueError("noise_sigma cannot be negative")

    candidates = [{"x": i / 100.0} for i in range(101)]
    results: List[Dict[str, object]] = []
    for case_index, (name, first, second) in enumerate(_cases()):
        models = [first, second]
        recommendation = recommend_discriminating_experiments(
            models, candidates, top_k=1
        )[0]
        active_x = recommendation.candidate_dict()["x"]
        rng = random.Random(seed + case_index)
        correct = {"active": 0, "random": 0, "boundary": 0}
        disagreement = {"active": 0.0, "random": 0.0, "boundary": 0.0}

        for trial in range(repetitions):
            truth_index = trial % 2
            random_x = rng.choice(candidates)["x"]
            boundary_x = rng.choice((0.0, 1.0))
            active_noise = rng.gauss(0.0, noise_sigma)
            random_noise = rng.gauss(0.0, noise_sigma)
            boundary_noise = rng.gauss(0.0, noise_sigma)

            for strategy, x_value, noise in (
                ("active", active_x, active_noise),
                ("random", random_x, random_noise),
                ("boundary", boundary_x, boundary_noise),
            ):
                correct[strategy] += int(_classify(models, x_value, truth_index, noise))
                predictions = [model.predict_one({"x": x_value}) for model in models]
                disagreement[strategy] += abs(predictions[0] - predictions[1])

        results.append({
            "case": name,
            "active_candidate_x": active_x,
            "active_candidate_disagreement": recommendation.disagreement,
            "accuracy": {key: value / repetitions for key, value in correct.items()},
            "mean_model_gap": {
                key: value / repetitions for key, value in disagreement.items()
            },
            "trials_per_strategy": repetitions,
        })

    totals = {
        strategy: sum(float(item["accuracy"][strategy]) for item in results) / len(results)
        for strategy in ("active", "random", "boundary")
    }
    return {
        "benchmark": "BURHAN Active Experiment Selection v1",
        "seed": seed,
        "noise_sigma": noise_sigma,
        "repetitions_per_case_per_strategy": repetitions,
        "measurement_budget_per_trial": 1,
        "cases": results,
        "mean_accuracy_across_cases": totals,
        "active_beats_random": totals["active"] > totals["random"],
        "active_beats_boundary": totals["active"] > totals["boundary"],
        "limitations": [
            "three hand-designed synthetic polynomial hypothesis pairs",
            "one noisy measurement per trial; Gaussian noise with fixed known scale",
            "hypotheses are supplied, not discovered from raw observations in this benchmark",
            "random and boundary baselines are simple reference policies, not exhaustive baselines",
            "does not establish causal identification, calibrated uncertainty, or real-world performance",
        ],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    parser.add_argument("--repetitions", type=int, default=500)
    parser.add_argument("--noise-sigma", type=float, default=0.02)
    parser.add_argument("--seed", type=int, default=20261219)
    args = parser.parse_args()
    report = run(args.repetitions, args.noise_sigma, args.seed)
    rendered = json.dumps(report, indent=2, sort_keys=True)
    print(rendered)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\\n", encoding="utf-8")
    if not report["active_beats_random"] or not report["active_beats_boundary"]:
        raise SystemExit("active selection did not beat both baselines")

"""Multi-seed QMS-METHQAL benchmark, including the standalone S_mithqal readout.

Exploratory synthetic harness for four named stress patterns. It imports the
repository production class directly. It is NOT the user's original
irrefutable_github_qms_suite.py and does NOT reproduce their reported results.
QMS_p_only is the instantaneous QMS p-state norm, not CIM v1.
"""
from __future__ import annotations

import json
import math
import random
from typing import Dict, List, Sequence, Tuple

from burhan.qms_methqal import QMSMethqal


def average_precision(y_true: Sequence[int], scores: Sequence[float]) -> float:
    """Tie-aware non-interpolated AP; all equal-score samples enter together."""
    positives = sum(y_true)
    if positives == 0:
        return 0.0
    groups: Dict[float, List[int]] = {}
    for score, label in zip(scores, y_true):
        groups.setdefault(float(score), []).append(int(label))
    true_positives = 0
    seen = 0
    ap = 0.0
    for score in sorted(groups, reverse=True):
        labels = groups[score]
        group_positives = sum(labels)
        seen += len(labels)
        true_positives += group_positives
        recall_increment = group_positives / positives
        precision_at_threshold = true_positives / seen
        ap += recall_increment * precision_at_threshold
    return ap


def sign_test_pvalue(wins: int, losses: int) -> float:
    n = wins + losses
    if not n:
        return 1.0
    k = min(wins, losses)
    return min(1.0, 2.0 * sum(math.comb(n, i) for i in range(k + 1)) * 0.5**n)


def mean_std(values: Sequence[float]) -> Tuple[float, float]:
    mean = sum(values) / len(values)
    variance = sum((value - mean) ** 2 for value in values) / max(1, len(values) - 1)
    return mean, math.sqrt(variance)


def make_graph(dimension: int):
    names = [f"n{i}" for i in range(dimension)]
    weights = [[0.0] * dimension for _ in range(dimension)]
    for i in range(dimension):
        weights[(i + 1) % dimension][i] = 1.0
        weights[(i + 2) % dimension][i] = 0.5
    return names, weights


def run_detectors(sequence, names, weights, eta=0.97):
    dimension = len(names)
    monitor = QMSMethqal(names, weights, eta=eta)
    scores = {
        "raw_L2": [], "plain_EWMA_97": [], "QMS_p_only": [],
        "QMS_Srank_97": [], "QMS_Smax_97": [], "QMS_Smithqal_97": [],
    }
    ewma_memory = [0.0] * dimension
    for row in sequence:
        scores["raw_L2"].append(math.sqrt(sum(value * value for value in row)))
        ewma_norm_sq = 0.0
        for i, value in enumerate(row):
            ewma_memory[i] = eta * ewma_memory[i] + (1.0 - eta) * value
            ewma_norm_sq += ewma_memory[i] ** 2
        scores["plain_EWMA_97"].append(math.sqrt(ewma_norm_sq))

        output = monitor.observe(dict(zip(names, row)))
        p_norm = math.sqrt(sum(value * value for value in output["p_state"].values()))
        scores["QMS_p_only"].append(p_norm)
        scores["QMS_Srank_97"].append(output["S_rank"])
        scores["QMS_Smax_97"].append(output["S_max"])
        scores["QMS_Smithqal_97"].append(output["S_mithqal"])
    return scores


def generate_regime(regime: str, seed: int, dimension: int = 12, ticks: int = 800):
    rng = random.Random(seed)
    sequence = [[rng.gauss(0.0, 1.0) for _ in range(dimension)] for _ in range(ticks)]
    labels = [0] * ticks

    if regime == "R1_graph_propagated_drift":
        for start, source in ((180, 1), (500, 7)):
            for tick in range(start, start + 180):
                sequence[tick][source] += 0.45
                sequence[tick][(source + 1) % dimension] += 0.25
                sequence[tick][(source + 2) % dimension] += 0.25
                labels[tick] = 1
    elif regime == "R2_colored_AR1_noise_drift":
        rho = 0.60
        scale = math.sqrt(1.0 - rho * rho)
        current = [0.0] * dimension
        sequence = []
        for _ in range(ticks):
            current = [rho * current[i] + scale * rng.gauss(0.0, 1.0) for i in range(dimension)]
            sequence.append(list(current))
        for start, source in ((180, 3), (500, 9)):
            for tick in range(start, start + 160):
                sequence[tick][source] += 0.65
                labels[tick] = 1
    elif regime == "R3_operating_point_shift":
        for tick in range(350, ticks):
            for i in range(dimension):
                sequence[tick][i] += 0.30
        for tick in range(520, 620):
            sequence[tick][4] += 1.60
            labels[tick] = 1
    elif regime == "R4_decoy_plus_stealth":
        for tick in range(150, 160):
            sequence[tick][0] += 4.0
            labels[tick] = 1
        for tick in range(450, 630):
            sequence[tick][6] += 0.55
            labels[tick] = 1
    else:
        raise ValueError(regime)
    return sequence, labels


def paired_result(candidate, reference):
    wins = sum(a > b for a, b in zip(candidate, reference))
    losses = sum(a < b for a, b in zip(candidate, reference))
    delta = sum(a - b for a, b in zip(candidate, reference)) / len(candidate)
    return {
        "wins": f"{wins}/{len(candidate)}",
        "mean_delta_ap": round(delta, 6),
        "p_sign_test": round(sign_test_pvalue(wins, losses), 8),
        "ties": len(candidate) - wins - losses,
    }


def main():
    dimension = 12
    seeds = 30
    names, weights = make_graph(dimension)
    models = [
        "raw_L2", "plain_EWMA_97", "QMS_p_only", "QMS_Srank_97",
        "QMS_Smax_97", "QMS_Smithqal_97",
    ]
    regimes = [
        "R1_graph_propagated_drift",
        "R2_colored_AR1_noise_drift",
        "R3_operating_point_shift",
        "R4_decoy_plus_stealth",
    ]
    summary = {"n_seeds": seeds, "dimension": dimension, "regimes": {}}
    for regime_index, regime in enumerate(regimes):
        ap = {model: [] for model in models}
        for seed_index in range(seeds):
            sequence, labels = generate_regime(
                regime, seed=1000 * (regime_index + 1) + seed_index, dimension=dimension
            )
            detector_scores = run_detectors(sequence, names, weights)
            for model in models:
                ap[model].append(average_precision(labels, detector_scores[model]))

        stats = {}
        for model in models:
            mean, std = mean_std(ap[model])
            stats[model] = {"ap_mean": round(mean, 4), "ap_std": round(std, 4)}

        comparisons = {}
        for candidate in ("QMS_Srank_97", "QMS_Smithqal_97", "QMS_Smax_97"):
            for reference in ("plain_EWMA_97", "QMS_p_only", "raw_L2"):
                comparisons[f"{candidate}_vs_{reference}"] = paired_result(
                    ap[candidate], ap[reference]
                )
        summary["regimes"][regime] = {"stats": stats, "paired_tests": comparisons}

    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()

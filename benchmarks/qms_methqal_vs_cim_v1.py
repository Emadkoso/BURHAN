"""Controlled synthetic comparison: QMS-METHQAL temporal readout vs CIM-v1 state readout.

This is a deterministic stress test, not real-data validation. Both methods
receive identical per-node observations and identical recurrent-state dynamics.
QMS-METHQAL adds its EWMA memory term to the component readout. The benchmark
reports average precision separately for sustained low-amplitude events and
isolated spikes; it does not claim general superiority.
Run from the repository root:
    python benchmarks/qms_methqal_vs_cim_v1.py
"""
from __future__ import annotations

import json
import math
import random
from typing import Dict, List, Tuple

from burhan.qms_methqal import QMSMethqal
from research.cim.core import step as cim_step


NODES = ("a", "b", "c")
STEPS = 120
EPISODES = 100
ALPHA, BETA, GAMMA = 0.70, 0.25, 0.50
NOISE_SD = 0.02


def average_precision(labels: List[int], scores: List[float]) -> float:
    positives = sum(labels)
    if not positives:
        return 0.0
    pairs = sorted(zip(scores, labels), key=lambda pair: pair[0], reverse=True)
    true_positive = 0
    seen = 0
    area = 0.0
    index = 0
    while index < len(pairs):
        end = index
        group_positive = 0
        while end < len(pairs) and pairs[end][0] == pairs[index][0]:
            group_positive += pairs[end][1]
            end += 1
        true_positive += group_positive
        seen = end
        area += (group_positive / positives) * (true_positive / seen)
        index = end
    return area


def run_scenario(kind: str, seed: int = 20261219) -> Dict[str, float]:
    if kind not in ("persistent_low", "isolated_spike"):
        raise ValueError("unknown scenario")
    rng = random.Random(seed)
    labels: List[int] = []
    cim_scores: List[float] = []
    qms_scores: List[float] = []
    qms_095_scores: List[float] = []
    zero_weights = [[0.0] * len(NODES) for _ in NODES]

    for episode_index in range(EPISODES):
        event_present = episode_index % 2 == 0
        event_node = episode_index % len(NODES)
        start = 25 + (episode_index * 7) % 55
        duration = 12 if kind == "persistent_low" else 1
        amplitude = 0.12 if kind == "persistent_low" else 0.80

        cim_state = [0.0] * len(NODES)
        qms = QMSMethqal(
            NODES, zero_weights, alpha=ALPHA, beta=BETA, gamma=GAMMA,
            tau=0.0, eta=0.97,
        )
        qms_095 = QMSMethqal(
            NODES, zero_weights, alpha=ALPHA, beta=BETA, gamma=GAMMA,
            tau=0.0, eta=0.95,
        )

        for tick in range(STEPS):
            observation = [rng.gauss(0.0, NOISE_SD) for _ in NODES]
            active = event_present and start <= tick < start + duration
            if active:
                observation[event_node] += amplitude

            cim_state = cim_step(
                cim_state, zero_weights, observation, [0.0] * len(NODES),
                alpha=ALPHA, beta=BETA, gamma=GAMMA, threshold=0.0,
            )
            deviations = dict(zip(NODES, observation))
            qms_result = qms.observe(deviations)
            qms_095_result = qms_095.observe(deviations)

            labels.append(int(active))
            cim_scores.append(max(abs(value) for value in cim_state))
            qms_scores.append(qms_result["S_max"])
            qms_095_scores.append(qms_095_result["S_max"])

    return {
        "episodes": EPISODES,
        "steps_per_episode": STEPS,
        "positive_rate": sum(labels) / len(labels),
        "cim_v1_ap": average_precision(labels, cim_scores),
        "qms_methqal_eta_0_97_ap": average_precision(labels, qms_scores),
        "qms_methqal_eta_0_95_ap": average_precision(labels, qms_095_scores),
    }


def run() -> Dict[str, object]:
    return {
        "protocol": {
            "seed": 20261219,
            "episodes": EPISODES,
            "steps_per_episode": STEPS,
            "nodes": list(NODES),
            "noise_sd": NOISE_SD,
            "shared_dynamics": {
                "alpha": ALPHA, "beta": BETA, "gamma": GAMMA, "tau": 0.0,
            },
            "event_design": {
                "persistent_low": {"amplitude": 0.12, "duration_steps": 12},
                "isolated_spike": {"amplitude": 0.80, "duration_steps": 1},
                "event_episode_fraction": 0.5,
            },
            "readouts": {
                "cim_v1": "max absolute recurrent state",
                "qms_methqal": "S_max with EWMA memory; eta varied only",
            },
            "metric": "pooled average precision; scores are not probabilities",
        },
        "results": {
            "persistent_low": run_scenario("persistent_low"),
            "isolated_spike": run_scenario("isolated_spike"),
        },
        "limitations": [
            "synthetic generator is visible and intentionally simple",
            "one fixed seed and fixed parameters; no tuning or confidence intervals",
            "the CIM-v1 and QMS-METHQAL readouts are distinct by design",
            "not a replication of SKAB results or a real-world deployment study",
            "average precision measures ranking, not calibration or causality",
        ],
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))

"""Deterministic multi-node specificity benchmark for the experimental CIM monitor.

Synthetic only: evaluates candidate detection on a directed chain and false
candidate emission on predeclared negative controls. It is not a causal or
real-world validation.
"""
from __future__ import annotations

import json
import random
from typing import Any

from burhan.cim_monitor import CIMPropagationMonitor


NODES = [f"node_{i}" for i in range(6)]
CHAIN = [[0.0 for _ in NODES] for _ in NODES]
for _i in range(1, len(NODES)):
    CHAIN[_i][_i - 1] = 1.0

REVERSED = [[0.0 for _ in NODES] for _ in NODES]
for _i in range(1, len(NODES)):
    REVERSED[_i - 1][_i] = 1.0

NO_EDGE = [[0.0 for _ in NODES] for _ in NODES]


def _monitor(weights: list[list[float]]) -> CIMPropagationMonitor:
    return CIMPropagationMonitor(
        NODES, weights, alpha=0.10, beta=0.70, gamma=1.0, tau=0.005,
        local_threshold=0.25, signal_threshold=0.05,
    )


def _episode(kind: str, amplitude: float) -> dict[str, Any]:
    if kind in ("no_edge", "self_decay"):
        monitor = _monitor(NO_EDGE)
        source = 0
    elif kind == "reversed_edge":
        monitor = _monitor(REVERSED)
        source = 0
    else:
        monitor = _monitor(CHAIN)
        source = 5 if kind == "isolated_disturbance" else 0

    candidate_nodes: set[str] = set()
    local_anomaly_nodes: set[str] = set()
    for tick in range(6):
        deviations = {name: 0.0 for name in NODES}
        if tick == 0:
            deviations[NODES[source]] = amplitude
        result = monitor.observe(deviations)
        candidate_nodes.update(result["propagation_candidates"])
        local_anomaly_nodes.update(result["local_anomaly_components"])

    if kind == "positive_chain":
        expected = set(NODES[1:])
    else:
        expected = set()
    return {
        "candidate_nodes": sorted(candidate_nodes),
        "expected_nodes": sorted(expected),
        "detected": bool(candidate_nodes & expected),
        "false_candidate": bool(candidate_nodes - expected),
        "local_anomaly_nodes": sorted(local_anomaly_nodes),
    }


def run_benchmark(episodes_per_case: int = 100, seed: int = 20261219) -> dict[str, Any]:
    """Run fixed six-node cases with episode-level scoring and reproducible jitter."""
    if episodes_per_case < 1:
        raise ValueError("episodes_per_case must be >= 1")
    rng = random.Random(seed)
    cases = (
        "positive_chain", "no_edge", "reversed_edge",
        "isolated_disturbance", "self_decay",
    )
    summary: dict[str, Any] = {}
    for kind in cases:
        rows = [_episode(kind, rng.uniform(0.9, 1.1)) for _ in range(episodes_per_case)]
        if kind == "positive_chain":
            summary[kind] = {
                "episodes": len(rows),
                "episode_detection_rate": sum(row["detected"] for row in rows) / len(rows),
                "episodes_with_false_candidates": sum(row["false_candidate"] for row in rows),
                "candidate_node_recall": (
                    sum(len(set(row["candidate_nodes"]) & set(row["expected_nodes"])) for row in rows)
                    / (len(rows) * (len(NODES) - 1))
                ),
            }
        else:
            summary[kind] = {
                "episodes": len(rows),
                "false_candidate_episode_rate": sum(row["false_candidate"] for row in rows) / len(rows),
                "episodes_with_any_candidate": sum(bool(row["candidate_nodes"]) for row in rows),
            }
    negative_rates = [
        summary[kind]["false_candidate_episode_rate"]
        for kind in cases if kind != "positive_chain"
    ]
    return {
        "benchmark": "cim_multinode_specificity_v1",
        "model": "frozen CIM monitor; no LLM",
        "nodes": NODES,
        "topology": "six-node directed chain for positive and selected negative cases",
        "episodes_per_case": episodes_per_case,
        "seed": seed,
        "cases": summary,
        "mean_negative_false_candidate_episode_rate": sum(negative_rates) / len(negative_rates),
        "limitations": [
            "synthetic six-node graph only",
            "known topology and scripted disturbances",
            "candidate specificity is not causal identification",
            "does not establish real-world predictive performance",
        ],
    }


if __name__ == "__main__":
    print(json.dumps(run_benchmark(), indent=2, sort_keys=True))

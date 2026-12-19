"""Held-out randomized-topology stress test for the experimental CIM monitor.

All graphs and disturbances are synthetic and generated from fixed seeds.
The benchmark scores candidate nodes against graph reachability, not causality.
"""
from __future__ import annotations

import json
import random
from typing import Any

from burhan.cim_monitor import CIMPropagationMonitor

NODES = [f"node_{i}" for i in range(8)]
ALPHA = 0.05
BETA = 0.80
GAMMA = 1.0
TAU = 0.002
LOCAL_THRESHOLD = 0.20
SIGNAL_THRESHOLD = 0.02
TICKS = 9


def _dag(seed: int, *, start: int = 0, stop: int = 8, edge_probability: float = 0.34) -> list[list[float]]:
    rng = random.Random(seed)
    matrix = [[0.0 for _ in NODES] for _ in NODES]
    for source in range(start, stop):
        for target in range(source + 1, stop):
            if rng.random() < edge_probability:
                matrix[target][source] = rng.uniform(0.75, 1.25)
    if stop - start > 1 and not any(matrix[target][start] for target in range(start + 1, stop)):
        matrix[start + 1][start] = 1.0
    return matrix


def _reverse(matrix: list[list[float]]) -> list[list[float]]:
    return [list(row) for row in zip(*matrix)]


def _descendants(matrix: list[list[float]], sources: set[int]) -> set[int]:
    reached = set(sources)
    frontier = list(sources)
    while frontier:
        source = frontier.pop()
        for target in range(len(NODES)):
            if matrix[target][source] > 0 and target not in reached:
                reached.add(target)
                frontier.append(target)
    return reached - sources


def _run_episode(matrix: list[list[float]], sources: set[int], amplitude: float) -> set[int]:
    monitor = CIMPropagationMonitor(
        NODES, matrix, alpha=ALPHA, beta=BETA, gamma=GAMMA, tau=TAU,
        local_threshold=LOCAL_THRESHOLD, signal_threshold=SIGNAL_THRESHOLD,
    )
    candidates: set[int] = set()
    for tick in range(TICKS):
        deviations = {name: 0.0 for name in NODES}
        if tick == 0:
            for source in sources:
                deviations[NODES[source]] = amplitude
        result = monitor.observe(deviations)
        candidates.update(NODES.index(name) for name in result["propagation_candidates"])
    return candidates


def _score(rows: list[tuple[set[int], set[int]]]) -> dict[str, Any]:
    tp = sum(len(predicted & expected) for predicted, expected in rows)
    fp = sum(len(predicted - expected) for predicted, expected in rows)
    fn = sum(len(expected - predicted) for predicted, expected in rows)
    episode_fp = sum(bool(predicted - expected) for predicted, expected in rows)
    episode_detected = sum(bool(predicted & expected) for predicted, expected in rows)
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    return {
        "episodes": len(rows),
        "candidate_node_precision": precision,
        "candidate_node_recall": recall,
        "false_candidate_episode_rate": episode_fp / len(rows),
        "episode_detection_rate": episode_detected / len(rows),
        "true_positive_nodes": tp,
        "false_positive_nodes": fp,
        "missed_reachable_nodes": fn,
    }


def run_benchmark(graph_seeds: int = 40, seed: int = 20261219) -> dict[str, Any]:
    """Evaluate fixed held-out graph seeds; no parameter fitting or test tuning."""
    if graph_seeds < 1:
        raise ValueError("graph_seeds must be >= 1")
    rng = random.Random(seed)
    cases: dict[str, list[tuple[set[int], set[int]]]] = {
        "random_dag_cascade": [],
        "reversed_dag_no_path": [],
        "source_out_edges_removed": [],
        "sink_local_disturbance": [],
        "disconnected_components": [],
        "two_independent_sources": [],
    }
    for graph_seed in range(seed, seed + graph_seeds):
        amplitude = rng.uniform(0.9, 1.1)
        dag = _dag(graph_seed)
        expected = _descendants(dag, {0})
        cases["random_dag_cascade"].append((_run_episode(dag, {0}, amplitude), expected))

        reversed_dag = _reverse(dag)
        cases["reversed_dag_no_path"].append((_run_episode(reversed_dag, {0}, amplitude), set()))

        isolated = [row[:] for row in dag]
        for target in range(len(NODES)):
            isolated[target][0] = 0.0
        cases["source_out_edges_removed"].append((_run_episode(isolated, {0}, amplitude), set()))

        cases["sink_local_disturbance"].append((_run_episode(dag, {7}, amplitude), set()))

        disconnected = _dag(graph_seed + 100_000, start=0, stop=4)
        second = _dag(graph_seed + 200_000, start=4, stop=8)
        for i in range(4, 8):
            for j in range(4, 8):
                disconnected[i][j] = second[i][j]
        cases["disconnected_components"].append((_run_episode(disconnected, {0}, amplitude), _descendants(disconnected, {0})))

        independent = _run_episode(disconnected, {0, 4}, amplitude)
        independent_expected = _descendants(disconnected, {0, 4})
        cases["two_independent_sources"].append((independent, independent_expected))

    summaries = {name: _score(rows) for name, rows in cases.items()}
    negative_names = (
        "reversed_dag_no_path", "source_out_edges_removed",
        "sink_local_disturbance", "disconnected_components",
    )
    return {
        "benchmark": "cim_randomized_topology_stress_v1",
        "model": "frozen CIMPropagationMonitor; no LLM",
        "nodes": len(NODES),
        "graph_seeds": graph_seeds,
        "seed_start": seed,
        "held_out_seed_policy": "all graph seeds are fixed evaluation seeds; no fitting or threshold selection",
        "monitor_parameters": {
            "alpha": ALPHA, "beta": BETA, "gamma": GAMMA, "tau": TAU,
            "local_threshold": LOCAL_THRESHOLD, "signal_threshold": SIGNAL_THRESHOLD,
            "ticks": TICKS,
        },
        "cases": summaries,
        "mean_negative_false_candidate_episode_rate": sum(
            summaries[name]["false_candidate_episode_rate"] for name in negative_names
        ) / len(negative_names),
        "limitations": [
            "synthetic eight-node DAGs with known topology only",
            "graph reachability is an evaluation oracle, not proof of physical propagation",
            "fixed monitor parameters and finite graph-seed sample",
            "does not establish causality, real-world predictive performance, or LLM benefit",
        ],
    }


if __name__ == "__main__":
    print(json.dumps(run_benchmark(), indent=2, sort_keys=True))

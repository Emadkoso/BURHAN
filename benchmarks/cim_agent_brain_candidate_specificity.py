"""Predeclared CIM candidate-specificity matrix for the Agent Brain bridge.

All cases are deterministic synthetic controls. The positive cascade is a
sensitivity check; the four controls test whether local decay, reversed edges,
or independent local events are mislabeled as cross-component propagation.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

# Running a script by path puts benchmarks/ on sys.path, not the repository root.
REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from burhan.cim_monitor import CIMPropagationMonitor


NAMES = ["upstream", "downstream"]
CHAIN = [[0.0, 0.0], [1.0, 0.0]]
NO_EDGE = [[0.0, 0.0], [0.0, 0.0]]
REVERSED = [[0.0, 1.0], [0.0, 0.0]]


def _run(weights: list[list[float]], samples: list[dict[str, float]]) -> list[dict[str, Any]]:
    monitor = CIMPropagationMonitor(
        NAMES, weights, alpha=0.30, beta=0.40, gamma=1.0, tau=0.01,
        local_threshold=0.25, signal_threshold=0.10,
    )
    return [monitor.observe(sample) for sample in samples]


def run_matrix() -> dict[str, Any]:
    cases = {
        "positive_forward_cascade": {
            "weights": CHAIN,
            "samples": [
                {"upstream": 1.0, "downstream": 0.0},
                {"upstream": 0.0, "downstream": 0.0},
            ],
            "expected_downstream_candidate": True,
            "kind": "positive_control",
        },
        "no_edge": {
            "weights": NO_EDGE,
            "samples": [
                {"upstream": 1.0, "downstream": 0.0},
                {"upstream": 0.0, "downstream": 0.0},
            ],
            "expected_downstream_candidate": False,
            "kind": "negative_control",
        },
        "reversed_edge": {
            "weights": REVERSED,
            "samples": [
                {"upstream": 1.0, "downstream": 0.0},
                {"upstream": 0.0, "downstream": 0.0},
            ],
            "expected_downstream_candidate": False,
            "kind": "negative_control",
        },
        "independent_downstream_event": {
            "weights": CHAIN,
            "samples": [
                {"upstream": 0.0, "downstream": 0.0},
                {"upstream": 0.0, "downstream": 1.0},
                {"upstream": 0.0, "downstream": 0.0},
            ],
            "expected_downstream_candidate": False,
            "kind": "negative_control",
        },
        "self_decay_without_edges": {
            "weights": NO_EDGE,
            "samples": [
                {"upstream": 1.0, "downstream": 0.0},
                {"upstream": 0.0, "downstream": 0.0},
                {"upstream": 0.0, "downstream": 0.0},
            ],
            "expected_downstream_candidate": False,
            "kind": "negative_control",
        },
    }
    results = []
    for name, case in cases.items():
        ticks = _run(case["weights"], case["samples"])
        downstream_candidates = [
            tick["tick"] for tick in ticks
            if "downstream" in tick["propagation_candidates"]
        ]
        results.append({
            "case": name,
            "kind": case["kind"],
            "expected_downstream_candidate": case["expected_downstream_candidate"],
            "observed_downstream_candidate_ticks": downstream_candidates,
            "passed": bool(downstream_candidates) == case["expected_downstream_candidate"],
            "ticks": ticks,
        })
    controls = [item for item in results if item["kind"] == "negative_control"]
    positive = next(item for item in results if item["kind"] == "positive_control")
    return {
        "benchmark": "cim_agent_brain_candidate_specificity_v1",
        "model_type": "deterministic monitor-only synthetic protocol",
        "frozen_parameters": {
            "alpha": 0.30, "beta": 0.40, "gamma": 1.0, "tau": 0.01,
            "local_threshold": 0.25, "signal_threshold": 0.10,
        },
        "case_count": len(results),
        "negative_control_count": len(controls),
        "negative_controls_passed": sum(item["passed"] for item in controls),
        "positive_control_passed": positive["passed"],
        "all_cases_passed": all(item["passed"] for item in results),
        "results": results,
        "limitations": [
            "small deterministic synthetic matrix, not a statistical field evaluation",
            "does not validate graph correctness or physical causal relationships",
            "does not establish real-world early-warning performance",
        ],
    }


if __name__ == "__main__":
    print(json.dumps(run_matrix(), indent=2, sort_keys=True))

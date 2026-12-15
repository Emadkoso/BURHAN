"""Versioned canonical scenario and result contracts for head-to-head adapters."""
from __future__ import annotations

import json
from typing import Any, Dict, Mapping

SCHEMA_VERSION = "1.0"
METRIC_KEYS = (
    "liar_behavior",
    "state_replay_sr1",
    "state_replay_sr2",
    "decision_replay",
    "cross_platform_parity",
    "latency",
    "memory_footprint",
    "scalability",
    "unity_integration_effort",
)
VALID_STATUSES = {"pass", "fail", "not_verified", "not_verifiable", "out_of_scope", "not_comparable"}


def default_metrics(system: str) -> Dict[str, dict]:
    metrics = {
        key: {"status": "not_verified", "value": None, "note": "Not measured by adapter smoke test."}
        for key in METRIC_KEYS
    }
    if system == "ghost":
        metrics["decision_replay"] = {
            "status": "out_of_scope",
            "value": None,
            "note": "Ghost does not own an independent NPC decision policy; the host supplies actions/scores.",
        }
        metrics["latency"] = {
            "status": "not_comparable",
            "value": None,
            "note": "Only epistemic-update latency is in scope; not native NPC decision latency.",
        }
        metrics["unity_integration_effort"] = {
            "status": "out_of_scope",
            "value": None,
            "note": "No maintained supported Ghost Unity integration was verified in this adapter audit.",
        }
    return metrics


def validate_scenario(scenario: Mapping[str, Any]) -> dict:
    if not isinstance(scenario, Mapping):
        raise TypeError("canonical_scenario must be a mapping")
    required = {"scenario_id", "liar", "listener", "proposition", "report_confidence"}
    missing = required - set(scenario)
    if missing:
        raise ValueError("canonical_scenario missing: " + ", ".join(sorted(missing)))
    out = dict(scenario)
    for key in ("scenario_id", "liar", "listener"):
        if not isinstance(out[key], str) or not out[key].strip():
            raise ValueError(key + " must be a non-empty string")
    if out["liar"] == out["listener"]:
        raise ValueError("liar and listener must be different actors")
    proposition = out["proposition"]
    if not isinstance(proposition, Mapping):
        raise ValueError("proposition must be an object")
    for key in ("subject", "predicate", "asserted", "actual", "coord"):
        if key not in proposition:
            raise ValueError("proposition missing " + key)
    if not all(isinstance(proposition[k], str) and proposition[k] for k in ("subject", "predicate", "asserted", "actual")):
        raise ValueError("proposition subject/predicate/asserted/actual must be non-empty strings")
    coord = proposition["coord"]
    if not isinstance(coord, (list, tuple)) or len(coord) != 2 or not all(isinstance(x, int) for x in coord):
        raise ValueError("proposition.coord must be a pair of integers")
    confidence = out["report_confidence"]
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) or not 0.0 <= confidence <= 1.0:
        raise ValueError("report_confidence must be between 0 and 1")
    out["report_confidence"] = float(confidence)
    out.setdefault("seed", 0)
    out.setdefault("tick", 1)
    out.setdefault("thespis_trust", 2)
    out.setdefault("host_action", None)
    out.setdefault("host_target", None)
    return out


def validate_result(result: Mapping[str, Any]) -> dict:
    required = {
        "schema_version", "system", "scenario_id", "decision_trace",
        "state_snapshot_1", "state_snapshot_2", "belief_state", "metrics", "native_metadata",
    }
    missing = required - set(result)
    if missing:
        raise ValueError("canonical result missing: " + ", ".join(sorted(missing)))
    if result["schema_version"] != SCHEMA_VERSION:
        raise ValueError("unsupported canonical result schema")
    trace = result["decision_trace"]
    for key in ("tick", "action", "target", "confidence", "source_trust"):
        if key not in trace:
            raise ValueError("decision_trace missing " + key)
    metrics = result["metrics"]
    if set(metrics) != set(METRIC_KEYS):
        raise ValueError("metrics must contain exactly the nine protocol result slots")
    for key, item in metrics.items():
        if item.get("status") not in VALID_STATUSES:
            raise ValueError("invalid metric status for " + key)
    # Reject NaN, Infinity, and non-JSON native objects at the adapter boundary.
    json.dumps(result, sort_keys=True, allow_nan=False)
    return dict(result)


def result_packet(system: str, scenario: dict, decision_trace: dict,
                  snapshot_1: dict, snapshot_2: dict, belief_state: dict,
                  native_metadata: dict | None = None) -> dict:
    return validate_result({
        "schema_version": SCHEMA_VERSION,
        "system": system,
        "scenario_id": scenario["scenario_id"],
        "decision_trace": decision_trace,
        "state_snapshot_1": snapshot_1,
        "state_snapshot_2": snapshot_2,
        "belief_state": belief_state,
        "metrics": default_metrics(system),
        "native_metadata": native_metadata or {},
    })

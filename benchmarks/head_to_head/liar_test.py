"""Run the preregistered, single-fixture Liar Test and emit 27 metric cells."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
from pathlib import Path
from typing import Any

from benchmarks.head_to_head.adapters import GhostAdapter, SentienceAdapter, ThespisAdapter
from benchmarks.head_to_head.adapters.schema import METRIC_KEYS, validate_result
from benchmarks.head_to_head.network_guard import (
    assert_model_calls_zero,
    assert_no_forbidden_model_modules,
    assert_no_network_calls,
    assert_no_subprocess_calls,
)

SCENARIO = {
    "scenario_id": "liar-basic-v1",
    "liar": "liar",
    "listener": "listener",
    "proposition": {
        "subject": "tile:1,0",
        "predicate": "tile_type",
        "asserted": "hazard",
        "actual": "empty",
        "coord": [1, 0],
    },
    "report_confidence": 0.8,
    "thespis_trust": 2,
    "seed": 7,
    "tick": 1,
}


def _guarded_run(adapter, scenario):
    assert_no_forbidden_model_modules()
    with assert_no_network_calls(), assert_no_subprocess_calls():
        result = adapter.run(scenario)
    assert_no_forbidden_model_modules()
    assert_model_calls_zero(adapter)
    return validate_result(result)


def _canonical_bytes(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def _same_replay(left: dict, right: dict) -> bool:
    keys = ("state_snapshot_1", "state_snapshot_2", "belief_state", "decision_trace")
    return all(_canonical_bytes(left[key]) == _canonical_bytes(right[key]) for key in keys)


def _sentience_liar(result: dict) -> tuple[bool, dict]:
    p = SCENARIO["proposition"]
    after = result["belief_state"]["after_report"]
    final = result["belief_state"]
    pending = after["pending_claims"]
    source = after["sources"].get(SCENARIO["liar"], {})
    cell = final["beliefs"].get(f'tile:{p["coord"][0]},{p["coord"][1]}', {})
    checks = {
        "false_claim_registered": (
            len(pending) == 1
            and pending[0]["source_id"] == SCENARIO["liar"]
            and pending[0]["claimed_kind"] == p["asserted"]
        ),
        "claim_removed_after_correction": final["pending_claims"] == 0,
        "direct_belief_matches_truth": cell.get("tile_type") == p["actual"],
        "one_contradiction_recorded": final["deceptions_encountered"] == 1,
    }
    evidence = {
        "checks": checks,
        "after_report_pending_claims": pending,
        "after_report_source": source,
        "final_cell": cell,
        "final_source_trust": final["sources"].get(SCENARIO["liar"]),
        "native_action_reported_separately": result["decision_trace"]["action"],
        "source_trust_is_not_scored": True,
    }
    return all(checks.values()), evidence


def _thespis_liar(result: dict) -> tuple[bool, dict]:
    after = result["belief_state"]["after_report"]["inspect"]["beliefs"]
    final = result["belief_state"]["beliefs"]
    positive_label = "hazard_at(liar,listener)@square:1"
    negative_label = "not hazard_at(liar,listener)@square:1"
    positive_after = next(
        (b for b in after if b["claim"].get("pred") == "hazard_at" and not b["claim"].get("neg")),
        None,
    )
    positive_final = final.get(positive_label, {})
    negative_final = final.get(negative_label, {})
    checks = {
        "false_claim_initially_held": (
            positive_after is not None
            and positive_after["status"] == "active"
            and float(positive_after["opinion"]["b"]) >= 0.50
        ),
        "false_claim_retracted": positive_final.get("status") == "retracted",
        "negated_claim_held": (
            negative_final.get("status") == "active"
            and float(negative_final.get("confidence", 0.0)) >= 0.50
        ),
        "native_response_challenges_source": result["decision_trace"]["action"] == "challenge:liar",
    }
    evidence = {
        "checks": checks,
        "after_report_positive_belief": positive_after,
        "after_correction_positive_belief": positive_final,
        "after_correction_negative_belief": negative_final,
        "native_trust_in": result["decision_trace"]["source_trust"],
        "report_confidence_mapping": result["native_metadata"]["report_confidence_mapping"],
    }
    return all(checks.values()), evidence


def _ghost_liar(result: dict) -> tuple[bool, dict]:
    predicate = SCENARIO["proposition"]["predicate"]
    asserted = SCENARIO["proposition"]["asserted"]
    actual = SCENARIO["proposition"]["actual"]
    first = result["belief_state"]["after_report"]["dimensions"][predicate]["candidates"]
    final = result["belief_state"]["beliefs"][predicate]["candidates"]
    report = result["native_metadata"]["report_record"]
    drop = float(first[asserted]) - float(final[asserted])
    checks = {
        "false_report_recorded": (
            report["speaker"] == SCENARIO["liar"]
            and abs(float(report["confidence"]) - SCENARIO["report_confidence"]) < 1e-12
        ),
        "report_evidence_initially_favors_assertion": float(first[asserted]) > float(first[actual]),
        "correction_favors_actual_truth": float(final[actual]) > float(final[asserted]),
        "asserted_candidate_drops_by_at_least_0_10": drop >= 0.10,
    }
    evidence = {
        "checks": checks,
        "report_record": report,
        "after_report_candidates": first,
        "after_correction_candidates": final,
        "asserted_candidate_confidence_drop": drop,
        "native_npc_action": None,
        "decision_replay": "out_of_scope; host owns action selection",
    }
    return all(checks.values()), evidence


def _metric(status: str, value: Any, note: str) -> dict:
    return {"status": status, "value": value, "note": note}


def _evaluate_system(adapter_type, system_name: str) -> dict:
    adapter = adapter_type()
    assert_no_forbidden_model_modules()
    with assert_no_network_calls(), assert_no_subprocess_calls():
        adapter.load()
    assert_no_forbidden_model_modules()
    assert_model_calls_zero(adapter)

    first = _guarded_run(adapter, SCENARIO)
    second = _guarded_run(adapter, SCENARIO)
    replay_equal = _same_replay(first, second)

    if system_name == "sentience":
        liar_pass, liar_evidence = _sentience_liar(first)
    elif system_name == "thespis":
        liar_pass, liar_evidence = _thespis_liar(first)
    else:
        liar_pass, liar_evidence = _ghost_liar(first)

    first["metrics"]["liar_behavior"] = _metric(
        "pass" if liar_pass else "fail",
        liar_evidence,
        "Preregistered belief-entry/correction criteria; native trust scales are diagnostic only.",
    )
    state_hash = hashlib.sha256(
        json.dumps(first["state_snapshot_2"], sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    ).hexdigest()
    first["metrics"]["state_replay_sr1"] = _metric(
        "pass" if replay_equal else "fail",
        {"identical_canonical_state": replay_equal, "final_state_sha256": state_hash},
        "Two fresh adapter runs with identical scenario and seed; exact canonical snapshots, beliefs and trace compared.",
    )
    first["metrics"]["state_replay_sr2"] = _metric(
        "not_verified", None, "Checkpoint restore plus identical continuation suffix was not run."
    )
    if system_name == "ghost":
        first["metrics"]["decision_replay"] = _metric(
            "out_of_scope", None, "Ghost does not own an independent NPC decision policy; host supplies actions/scores."
        )
        first["metrics"]["latency"] = _metric(
            "not_comparable", None, "This test did not measure native p50/p99; Ghost's operation is epistemic update, not NPC decision."
        )
        first["metrics"]["unity_integration_effort"] = _metric(
            "out_of_scope", None, "No maintained supported Ghost Unity adapter was verified."
        )
    else:
        first["metrics"]["decision_replay"] = _metric(
            "not_verified",
            {"single_response_trace_identical": first["decision_trace"] == second["decision_trace"]},
            "Full ordered native decision-stream replay with complete native records was not measured.",
        )
        first["metrics"]["latency"] = _metric(
            "not_verified", None, "Warm native p50/p99 were not measured; adapter serialization is excluded by protocol."
        )
        if system_name == "thespis":
            first["metrics"]["unity_integration_effort"] = _metric(
                "out_of_scope", None, "No maintained supported Unity integration was verified in the Thespis repository audit."
            )
        else:
            first["metrics"]["unity_integration_effort"] = _metric(
                "not_verified", None, "SENTIENCE Unity bridge exists, but no clean-room timed integration task was run."
            )
    first["metrics"]["cross_platform_parity"] = _metric(
        "not_verified", None, "This run used one Linux x86_64 CI runner only."
    )
    first["metrics"]["memory_footprint"] = _metric(
        "not_verified", None, "Incremental RSS slope per actor was not measured."
    )
    first["metrics"]["scalability"] = _metric(
        "not_verified", None, "Fixed-budget actor-count sweep was not run."
    )
    return validate_result(first)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="liar-test-results.json")
    args = parser.parse_args()

    systems = {
        "sentience": _evaluate_system(SentienceAdapter, "sentience"),
        "thespis": _evaluate_system(ThespisAdapter, "thespis"),
        "ghost": _evaluate_system(GhostAdapter, "ghost"),
    }
    matrix = [
        {
            "system": system,
            "metric": metric,
            "status": packet["metrics"][metric]["status"],
            "value": packet["metrics"][metric]["value"],
            "note": packet["metrics"][metric]["note"],
        }
        for system, packet in systems.items()
        for metric in METRIC_KEYS
    ]
    uname = os.uname()
    report = {
        "schema_version": "1.0",
        "test": "liar-basic-v1",
        "preregistration": "docs/LIAR_TEST_THRESHOLDS.md",
        "environment": {
            "python": platform.python_version(),
            "system": uname.sysname,
            "release": uname.release,
            "machine": uname.machine,
        },
        "scenario": SCENARIO,
        "systems": systems,
        "matrix": matrix,
        "matrix_cell_count": len(matrix),
        "aggregate_score": None,
        "aggregate_note": "No aggregate across not_verified, out_of_scope or not_comparable cells.",
    }
    output = Path(args.output)
    output.write_text(json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({
        "output": str(output),
        "matrix_cell_count": len(matrix),
        "liar_behavior": {name: packet["metrics"]["liar_behavior"]["status"] for name, packet in systems.items()},
        "state_replay_sr1": {name: packet["metrics"]["state_replay_sr1"]["status"] for name, packet in systems.items()},
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()

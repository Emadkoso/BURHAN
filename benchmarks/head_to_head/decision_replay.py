"""Engine-level native decision replay: control continuation vs fresh restored instance."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any, Mapping

from benchmarks.head_to_head.decision_trace import compare_decision_traces, trace_fingerprint
from benchmarks.head_to_head.adapters.sentience import SentienceAdapter
from benchmarks.head_to_head.adapters.thespis import ThespisAdapter

REPLAY_SEEDS = (7, 19, 41, 73, 101)

SCENARIO = {
    "scenario_id": "liar-basic-v1",
    "liar": "liar",
    "listener": "listener",
    "proposition": {
        "subject": "tile:1,0", "predicate": "tile_type",
        "asserted": "hazard", "actual": "empty", "coord": [1, 0],
    },
    "report_confidence": 0.8, "thespis_trust": 2, "seed": 7, "tick": 1,
}


def _json_roundtrip(value: Any) -> Any:
    return json.loads(json.dumps(value, sort_keys=True, allow_nan=False))


def _sha(value: Any) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _sentience_observation(step: int, cells: list, scenario_id: str):
    from sentience.types import WorldObservation
    return WorldObservation(
        step=step, position=(0, 0), energy=100.0, max_energy=100.0,
        visible_cells=cells, scenario_name=scenario_id,
    )


def _sentience_suffix(brain, scenario: Mapping[str, Any]) -> list[dict]:
    from sentience.types import CellPerception, SignClaim, TileType
    p = scenario["proposition"]
    x, y = int(p["coord"][0]), int(p["coord"][1])
    claim = SignClaim(kind=p["asserted"], x=x, y=y)
    report = CellPerception(
        x=x, y=y, tile_type=TileType.SIGN.value,
        sign_claim=claim, sign_source=scenario["liar"],
    )
    correction = CellPerception(x=x, y=y, tile_type=p["actual"])
    observations = [
        _sentience_observation(int(scenario["tick"]), [report], scenario["scenario_id"]),
        _sentience_observation(int(scenario["tick"]) + 1, [correction], scenario["scenario_id"]),
    ]
    trace = []
    for observation in observations:
        command = brain.step(observation)
        # Capture the logical clock immediately after this decision. Reading it
        # after executing the full suffix would assign the final position twice.
        trace.append({
            "tick": int(brain.tii.current_tick),
            "sequence": int(brain.tii.current_sequence),
            "actor_id": str(scenario["listener"]),
            "action": str(getattr(command.action, "value", command.action)),
            "target": list(command.target) if command.target is not None else None,
            "reason": str(command.intent_reason),
            "confidence": float(command.confidence),
            "policy_state": {
                "algorithm": str(command.algorithm_used),
                "subgoal": str(command.subgoal),
                "is_escaping_stuck": bool(command.is_escaping_stuck),
            },
        })
    return trace


def run_sentience_replay(scenario: Mapping[str, Any] = SCENARIO) -> dict:
    from sentience.brain import NPCBrain

    adapter = SentienceAdapter().load()
    native = adapter.translate(scenario)
    def fresh():
        return NPCBrain(seed=native["seed"], persist_trust=True, ticks_per_game_day=86400)

    control = fresh()
    # Prefix P: one deterministic empty-world observation, identical on both paths.
    control.step(_sentience_observation(0, [], scenario["scenario_id"]))
    checkpoint = _json_roundtrip(control.to_dict())
    checkpoint_hash = _sha(checkpoint)
    restored = NPCBrain.from_dict(_json_roundtrip(checkpoint))
    left = _sentience_suffix(control, scenario)
    right = _sentience_suffix(restored, scenario)
    comparison = compare_decision_traces(left, right)
    return {
        "engine": "sentience", "engine_version": adapter.expected_version,
        "checkpoint_sha256": checkpoint_hash,
        "control_trace": left, "restored_trace": right,
        "control_trace_sha256": trace_fingerprint(left),
        "restored_trace_sha256": trace_fingerprint(right),
        "comparison": comparison,
    }


def _thespis_suffix(session, api, scenario: Mapping[str, Any]) -> list[dict]:
    Game, Session, Claim = api
    adapter = ThespisAdapter()
    native = adapter.translate(scenario)
    session.observe(
        "tell", native["liar"], native["listener"], claim=Claim(**native["claim"]),
        said=True, true=False,
    )
    session.observe(
        "direct_observation", native["listener"], native["liar"],
        claim=Claim(**native["negative_claim"]), said=False,
    )
    line = session.decide(native["listener"], "response", wait=True, explain=True)
    if line.id is None or line.action is None:
        raise AssertionError("Thespis produced no native decision in the replay suffix")
    if not line.id.startswith("d") or not line.id[1:].isdigit():
        raise AssertionError(f"unexpected native Thespis decision id: {line.id!r}")
    record = {
        "tick": int(session.world.phase),
        "sequence": int(line.id[1:]),
        "actor_id": str(line.npc),
        "action": str(line.action),
        "target": None,
        "reason": str(line.reason),
    }
    if line.explain is not None:
        record["policy_state"] = line.explain
    return [record]


def run_thespis_replay(scenario: Mapping[str, Any] = SCENARIO) -> dict:
    adapter = ThespisAdapter().load()
    native = adapter.translate(scenario)
    Game, Session, Claim = adapter._api
    game = Game.parse(native["game_toml"], name="decision_replay")
    control = Session.new(game, seed=int(scenario["seed"]))
    if control.mind.active:
        raise AssertionError("Thespis model voice must be inactive")
    # Prefix P: advance native logical time before checkpointing.
    control.tick(steps=int(scenario["tick"]))
    checkpoint = _json_roundtrip(control.snapshot())
    checkpoint_hash = _sha(checkpoint)
    restored = Session.restore(game, _json_roundtrip(checkpoint))
    left = _thespis_suffix(control, adapter._api, scenario)
    right = _thespis_suffix(restored, adapter._api, scenario)
    if control.mind.active or restored.mind.active:
        raise AssertionError("Thespis model voice became active during replay")
    comparison = compare_decision_traces(left, right)
    return {
        "engine": "thespis", "engine_version": adapter.expected_version,
        "checkpoint_sha256": checkpoint_hash,
        "control_trace": left, "restored_trace": right,
        "control_trace_sha256": trace_fingerprint(left),
        "restored_trace_sha256": trace_fingerprint(right),
        "comparison": comparison,
    }


def run_decision_replay(scenario: Mapping[str, Any] = SCENARIO) -> dict:
    """Run one fixture/seed for backwards-compatible focused replay."""
    return {
        "schema_version": "1.0",
        "scenario_id": scenario["scenario_id"],
        "seed": int(scenario["seed"]),
        "engines": [run_sentience_replay(scenario), run_thespis_replay(scenario)],
    }


def run_decision_replay_matrix(
    seeds: tuple[int, ...] = REPLAY_SEEDS,
    scenario: Mapping[str, Any] = SCENARIO,
) -> dict:
    """Replay one preregistered fixture across fixed seeds; not a scenario sweep."""
    if not seeds or len(seeds) != len(set(seeds)):
        raise ValueError("replay seeds must be a non-empty sequence of unique integers")
    cases = []
    for seed in seeds:
        if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
            raise ValueError("replay seeds must be non-negative integers")
        case_scenario = dict(scenario)
        case_scenario["seed"] = seed
        cases.append(run_decision_replay(case_scenario))
    engine_summary = {}
    for engine in ("sentience", "thespis"):
        comparisons = [
            next(item for item in case["engines"] if item["engine"] == engine)["comparison"]
            for case in cases
        ]
        engine_summary[engine] = {
            "status": "pass" if all(item["status"] == "pass" for item in comparisons) else "fail",
            "cases": len(comparisons),
            "passed": sum(item["status"] == "pass" for item in comparisons),
            "failed_seeds": [
                cases[index]["seed"] for index, item in enumerate(comparisons)
                if item["status"] != "pass"
            ],
        }
    return {
        "schema_version": "1.1",
        "coverage_kind": "fixed_seed_replay_of_one_behavioral_fixture",
        "scenario_id": scenario["scenario_id"],
        "seeds": list(seeds),
        "case_count": len(cases),
        "engine_summary": engine_summary,
        "cases": cases,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, help="path for the machine-readable replay report")
    args = parser.parse_args()
    report = run_decision_replay_matrix()
    Path(args.output).write_text(json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n",
                                 encoding="utf-8")
    failed = [engine for engine, item in report["engine_summary"].items() if item["status"] != "pass"]
    if failed:
        raise SystemExit("native decision replay mismatch: " + ", ".join(failed))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Emit exact, per-engine semantic fingerprints for cross-platform parity."""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
from pathlib import Path

from benchmarks.head_to_head.adapters import GhostAdapter, SentienceAdapter, ThespisAdapter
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

ADAPTERS = (SentienceAdapter, ThespisAdapter, GhostAdapter)


def _canonical_json(value: dict) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def _check_runner(platform_id: str) -> dict:
    system = sys.platform
    machine = platform.machine().lower()
    if platform_id == "linux-x86_64":
        valid = system.startswith("linux") and machine in {"x86_64", "amd64"}
    elif platform_id == "linux-arm64":
        valid = system.startswith("linux") and machine in {"aarch64", "arm64"}
    elif platform_id == "macos-arm64":
        valid = system == "darwin" and machine in {"arm64", "aarch64"}
    else:
        raise ValueError("unknown platform_id: " + platform_id)
    if not valid:
        raise RuntimeError(
            f"runner mismatch for {platform_id}: sys.platform={system}, machine={machine}"
        )
    return {
        "platform_id": platform_id,
        "system": system,
        "machine": machine,
        "platform": platform.platform(),
        "python": platform.python_version(),
        "implementation": platform.python_implementation(),
    }


def _semantic_payload(result: dict) -> dict:
    # Timing, host details, packaging metadata and adapter-only diagnostics are
    # excluded. State and native decisions remain separate protocol outcomes.
    return {
        "state": {
            "schema_version": result["schema_version"],
            "system": result["system"],
            "scenario_id": result["scenario_id"],
            "state_snapshot_1": result["state_snapshot_1"],
            "state_snapshot_2": result["state_snapshot_2"],
            "belief_state": result["belief_state"],
        },
        "decision": result["decision_trace"],
    }


def _run_adapter(adapter_type) -> dict:
    outputs = []
    for _ in range(2):
        adapter = adapter_type()
        assert_no_forbidden_model_modules()
        with assert_no_network_calls(), assert_no_subprocess_calls():
            adapter.load()
            outputs.append(_semantic_payload(adapter.run(SCENARIO)))
        assert_model_calls_zero(adapter)
        assert_no_forbidden_model_modules()
    first, second = outputs
    assert first == second, f"{adapter_type.system} is not repeatable across fresh adapter instances on this runner"
    state_encoded = _canonical_json(first["state"])
    decision_encoded = _canonical_json(first["decision"])
    semantic_encoded = _canonical_json(first)
    return {
        "semantic_payload": first,
        "state_sha256": hashlib.sha256(state_encoded.encode("utf-8")).hexdigest(),
        "decision_sha256": hashlib.sha256(decision_encoded.encode("utf-8")).hexdigest(),
        "semantic_sha256": hashlib.sha256(semantic_encoded.encode("utf-8")).hexdigest(),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--platform-id", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    runner = _check_runner(args.platform_id)
    systems = {}
    for adapter_type in ADAPTERS:
        systems[adapter_type.system] = _run_adapter(adapter_type)

    packet = {
        "protocol": "SENTIENCE-cross-platform-parity-v1",
        "scenario": SCENARIO,
        "runner": runner,
        "systems": systems,
    }
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(_canonical_json(packet) + "\n", encoding="utf-8")
    print(json.dumps({
        "platform_id": runner["platform_id"],
        "systems": {name: data["semantic_sha256"] for name, data in systems.items()},
        "output": str(output),
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

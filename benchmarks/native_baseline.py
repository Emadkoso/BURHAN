#!/usr/bin/env python3
"""Run reproducible native SENTIENCE baseline cases and preserve raw JSON metrics."""
from __future__ import annotations
import argparse, json, platform, subprocess, sys
from pathlib import Path

NPC_COUNTS = (3, 200, 1000, 2000)
MODES = ("full", "cached")
ENERGY_SCENARIOS = (60.0, 85.0)

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runner", default="sentience/core/native/build/native_baseline_runner")
    parser.add_argument("--ticks", type=int, default=100)
    parser.add_argument("--output", default="native-baseline.json")
    args = parser.parse_args()
    if args.ticks < 20:
        parser.error("--ticks must be at least 20 to make tail percentiles useful.")
    runner = Path(args.runner)
    if not runner.is_file():
        parser.error(f"Native runner not found: {runner}")
    runs = []
    for count in NPC_COUNTS:
        for mode in MODES:
            for energy in ENERGY_SCENARIOS:
                command = [str(runner), "--npcs", str(count), "--ticks", str(args.ticks), "--mode", mode, "--energy", str(int(energy))]
                completed = subprocess.run(command, check=False, capture_output=True, text=True)
                if completed.returncode != 0:
                    sys.stderr.write(completed.stderr)
                    raise SystemExit(f"Benchmark failed for NPCs={count}, mode={mode}, exit={completed.returncode}")
                try:
                    result = json.loads(completed.stdout)
                except json.JSONDecodeError as exc:
                    raise SystemExit(f"Invalid JSON from native runner for NPCs={count}, mode={mode}: {exc}") from exc
                runs.append(result)
                latency, frame, alloc = result["decision_latency_ms"], result["frame_latency_ms"], result["allocation_telemetry"]
                print(f"NPCs={count:4d} energy={energy:4.0f} mode={mode:6s} decision p50/p95/p99={latency['p50']:.4f}/{latency['p95']:.4f}/{latency['p99']:.4f} ms "
                      f"frame p50/p95/p99={frame['p50']:.4f}/{frame['p95']:.4f}/{frame['p99']:.4f} ms "
                      f"operator-new={alloc['operator_new_calls']} "
                      f"cached-hits={result.get('cached_fast_hits', 0)} "
                      f"hash={result['parity_hash']}")
    report = {
        "schema_version": 1,
        "scope": "Native C++ core only; 64x64 deterministic synthetic world; 11x11 local observation window; sequential single-thread execution.",
        "host": {"system": platform.system(), "platform": platform.platform(), "machine": platform.machine(),
                 "processor": platform.processor(), "python": platform.python_version()},
        "ticks_per_case": args.ticks, "npc_counts": list(NPC_COUNTS), "modes": list(MODES), "energy_scenarios": list(ENERGY_SCENARIOS), "runs": runs,
        "limitations": [
            "RSS is process high-water RSS, not isolated per-NPC memory.",
            "Allocation telemetry counts current-thread C++ operator new/new[] calls during each native step; direct malloc is not intercepted.",
            "The benchmark is synthetic native-core data, not Unity/Unreal/Godot runtime performance.",
            "Parity hashes include deterministic command fields and exclude wall-clock tick_time_ms.",
            "The single-thread harness does not measure parallel execution."
        ]
    }
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Wrote {output}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

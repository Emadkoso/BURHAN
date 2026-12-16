#!/usr/bin/env python3
"""Emit reproducible offline mission and measured native C++ latency metrics."""
import json
import statistics
import time
from sentience_drone.simulator import DroneConfig, run_mission
from sentience.native_bridge import NativeNPCBrain
from sentience.types import WorldObservation


def main():
    scenarios = ["tunnel_collapse", "spoof", "low_battery", "clear_corridor"]
    missions = {}
    for index, scenario in enumerate(scenarios):
        result = run_mission(scenario, seed=700 + index,\n                             config=DroneConfig(battery_wh=2.0) if scenario == "low_battery" else None)
        missions[scenario] = {
            "reached_target": result.reached_target,
            "returned_home": result.returned_home,
            "landed": result.landed,
            "collisions": result.collisions,
            "max_speed_mps": round(result.max_speed_mps, 6),
            "max_speed_kmh": round(result.max_speed_mps * 3.6, 6),
            "battery_remaining_pct": round(result.battery_remaining_pct, 6),
            "ticks": result.ticks,
            "trajectory_sha256": result.trajectory_hash,
            "setpoint_sha256": result.setpoint_hash,
            "min_obstacle_clearance_m": round(result.min_obstacle_clearance_m, 6),
            "spoof_rejected": result.spoof_rejected,
        }
    a = run_mission("tunnel_collapse", seed=991)
    b = run_mission("tunnel_collapse", seed=991)
    replay_match = a.trajectory_hash == b.trajectory_hash and a.setpoint_hash == b.setpoint_hash

    brain = NativeNPCBrain(seed=20261216)
    obs = WorldObservation(step=0, position=(0, 0), energy=100.0, max_energy=100.0,
                           active_goal=(100, 0), visible_cells=[])
    for i in range(1000):
        obs.step = i
        brain.step(obs)
    samples = []
    for i in range(10000):
        obs.step = i + 1000
        start = time.perf_counter_ns()
        brain.step(obs)
        samples.append((time.perf_counter_ns() - start) / 1e6)
    latency = {
        "iterations": len(samples),
        "avg_ms": round(statistics.mean(samples), 6),
        "max_ms": round(max(samples), 6),
        "p95_ms": round(sorted(samples)[int(0.95 * (len(samples)-1))], 6),
        "under_0_2ms": max(samples) < 0.2,
    }
    report = {
        "scope": "offline kinematic harness + native C++ core microbenchmark; not PX4/Gazebo flight",
        "physics_dt_s": 0.02,
        "physics_rate_hz": 50,
        "missions": missions,
        "deterministic_replay_match": replay_match,
        "native_cpp_step_latency": latency,
    }
    print(json.dumps(report, indent=2, sort_keys=True))
    if not replay_match:
        raise SystemExit("deterministic replay mismatch")
    if any(v["collisions"] != 0 for v in missions.values()):
        raise SystemExit("offline harness collision detected")
    if not latency["under_0_2ms"]:
        raise SystemExit("native C++ step max latency is >= 0.2 ms")


if __name__ == "__main__":
    main()

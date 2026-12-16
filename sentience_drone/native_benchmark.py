#!/usr/bin/env python3
"""Measure real NativeNPCBrain.step latency; refuses to invent native metrics."""
import argparse
import statistics
import time
from sentience.native_bridge import NativeNPCBrain
from sentience.types import WorldObservation


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--iterations", type=int, default=10000)
    args = parser.parse_args()
    brain = NativeNPCBrain(seed=20261216)
    obs = WorldObservation(step=0, position=(0, 0), energy=100.0, max_energy=100.0,
                           active_goal=(100, 0), visible_cells=[])
    for i in range(1000):
        obs.step = i
        brain.step(obs)
    samples = []
    for i in range(args.iterations):
        obs.step = i + 1000
        start = time.perf_counter_ns()
        brain.step(obs)
        samples.append((time.perf_counter_ns() - start) / 1e6)
    print("native_step_iterations=%d" % len(samples))
    print("avg_ms=%.6f" % statistics.mean(samples))
    print("max_ms=%.6f" % max(samples))
    print("p95_ms=%.6f" % sorted(samples)[int(0.95 * (len(samples)-1))])
    if max(samples) >= 0.2:
        raise SystemExit("FAIL: max NativeNPCBrain.step latency is not below 0.2 ms")


if __name__ == "__main__":
    main()

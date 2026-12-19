"""Independent synthetic episode generator for CIM evaluation.

Only observations and contemporaneous reset events are exposed. Latent
state and future failure events are deliberately not returned as features.
"""
import math
import random


def episode(seed, steps=200, nodes=3):
    if steps < 1 or nodes < 2:
        raise ValueError("positive steps and at least two nodes required")
    rng = random.Random(seed)
    load = [0.0] * nodes
    delayed = [0.0] * nodes
    observations, resets, failures = [], [], []
    for t in range(steps):
        forcing = [max(0.0, rng.gauss(0.12, 0.13)) for _ in range(nodes)]
        new = [max(0.0, 0.91*load[i] + 0.12*delayed[(i-1)%nodes]
                   + forcing[i]**2 + 0.025*math.sin(t/13)) for i in range(nodes)]
        delayed, load = load, new
        failed = [v > 0.72 for v in load]
        obs = [max(0.0, forcing[i] + rng.gauss(0, 0.035)) for i in range(nodes)]
        observations.append(obs)
        resets.append(failed)
        failures.append(any(failed))
        load = [0.08 if failed[i] else load[i] for i in range(nodes)]
    return observations, resets, failures


def future_labels(failures, horizon):
    """Label t using failures strictly after t; omit incomplete tail."""
    if horizon < 1:
        raise ValueError("positive horizon required")
    return [any(failures[t+1:t+1+horizon])
            for t in range(max(0, len(failures)-horizon))]

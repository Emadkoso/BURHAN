"""Rare-event, delayed-cascade stress test for the frozen CIM reference.

A low-rate observable precursor is emitted at time t. Its latent load impulse
is applied at t+1, followed by one-step delayed propagation around a ring.
The CIM equation and fitted parameters are not changed by this generator.
"""
import json
import math
import random

import prospective_long as experiment

EVENT_RATE = 0.003
FAILURE_THRESHOLD = 0.65


def rare_episode(seed, steps=150, nodes=3):
    if steps < 2 or nodes < 2:
        raise ValueError("at least two steps and two nodes are required")

    rng = random.Random(seed)
    load = [0.0] * nodes
    delayed = [0.0] * nodes
    pending = [0.0] * nodes
    observations, resets, failures = [], [], []

    for _ in range(steps):
        event_node = rng.randrange(nodes) if rng.random() < EVENT_RATE else None
        forcing = [max(0.0, rng.gauss(0.025, 0.018)) for _ in range(nodes)]

        # A noisy, contemporaneous precursor is observable before the
        # corresponding latent impulse is applied on the next time step.
        obs = [
            max(
                0.0,
                forcing[i]
                + (0.22 if event_node == i else 0.0)
                + rng.gauss(0.0, 0.075),
            )
            for i in range(nodes)
        ]

        new_load = [
            max(
                0.0,
                0.78 * load[i]
                + 0.75 * delayed[(i - 1) % nodes]
                + pending[i]
                + forcing[i] ** 2,
            )
            for i in range(nodes)
        ]
        failed = [value > FAILURE_THRESHOLD for value in new_load]

        observations.append(obs)
        resets.append(failed)
        failures.append(any(failed))

        # Preserve pre-reset load for one-step downstream propagation;
        # local load itself is reset after a failure.
        delayed = list(new_load)
        load = [
            0.08 if failed[i] else new_load[i]
            for i in range(nodes)
        ]

        pending = [0.0] * nodes
        if event_node is not None:
            pending[event_node] = 0.90

    return observations, resets, failures


if __name__ == "__main__":
    experiment.episode = rare_episode
    print(json.dumps({str(h): experiment.run(h) for h in (15, 20, 30, 50)}, indent=2))

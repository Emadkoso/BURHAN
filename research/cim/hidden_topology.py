"""Independent hidden-topology stress generator for frozen CIM evaluation.

The graph is sampled per episode and is not exposed to the predictors.
Rare latent impulses arrive after a weak noisy precursor, then propagate
through heterogeneous directed edges with one- and two-step delays.
This is synthetic stress testing, not a physical model or causal proof.
"""
import random


EVENT_RATE = 0.0025
FAILURE_THRESHOLD = 0.34


def episode(seed, steps=150, nodes=3):
    if steps < 3 or nodes < 2:
        raise ValueError("at least three steps and two nodes are required")

    rng = random.Random(seed)
    # Episode-specific directed topology; deliberately not the CIM ring.
    edges = []
    for source in range(nodes):
        targets = [target for target in range(nodes) if target != source]
        target = rng.choice(targets)
        edges.append((source, target, rng.uniform(0.12, 0.22)))

    decay = [rng.uniform(0.58, 0.70) for _ in range(nodes)]
    load = [0.0] * nodes
    delay_one = [0.0] * nodes
    delay_two = [0.0] * nodes
    pending = [0.0] * nodes
    observations, resets, failures = [], [], []

    for _ in range(steps):
        event_node = rng.randrange(nodes) if rng.random() < EVENT_RATE else None
        forcing = [max(0.0, rng.gauss(0.025, 0.015)) for _ in range(nodes)]

        # The precursor is observable but noisy and weak; latent load,
        # event identity, and graph topology remain hidden from predictors.
        obs = [
            max(
                0.0,
                0.55 * load[i]
                + forcing[i]
                + (0.12 if event_node == i else 0.0)
                + rng.gauss(0.0, 0.075),
            )
            for i in range(nodes)
        ]

        incoming_one = [0.0] * nodes
        incoming_two = [0.0] * nodes
        for source, target, weight in edges:
            incoming_one[target] += weight * delay_one[source]
            incoming_two[target] += 0.45 * weight * delay_two[source]

        new_load = [
            max(
                0.0,
                decay[i] * load[i]
                + incoming_one[i]
                + incoming_two[i]
                + pending[i]
                + forcing[i] ** 2,
            )
            for i in range(nodes)
        ]
        failed = [value > FAILURE_THRESHOLD for value in new_load]

        observations.append(obs)
        resets.append(failed)
        failures.append(any(failed))

        delay_two = list(delay_one)
        delay_one = list(new_load)
        load = [0.04 if failed[i] else new_load[i] for i in range(nodes)]

        pending = [0.0] * nodes
        if event_node is not None:
            pending[event_node] = 0.70

    return observations, resets, failures

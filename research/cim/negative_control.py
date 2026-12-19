"""Negative-control evaluation: next-step events independent of all observations.

This deliberately tests absence of predictive information, not CIM superiority.
The frozen CIM feature construction and the existing threshold/MLP comparators
are evaluated against an explicit constant-prevalence AP baseline.
"""
import json
import random

from benchmark import features, fit_lasso, predict, average_precision
from nonlinear_baselines import threshold_fit, mlp_fit

EVENT_RATE = 0.04
STEPS = 180


def episode(seed, steps=STEPS, nodes=3, event_seed=None):
    """Return observations/resets and independent next-step event labels.

    Observation dynamics and event labels use disjoint PRNG streams. Event
    labels never enter observations, resets, or any state transition.
    """
    obs_rng = random.Random(seed)
    event_rng = random.Random((seed if event_seed is None else event_seed) ^ 0x5A17C9E3)
    observations, resets, events = [], [], []
    state = [0.0] * nodes
    for _ in range(steps):
        forcing = [obs_rng.gauss(0.0, 1.0) for _ in range(nodes)]
        state = [0.65 * state[i] + 0.35 * forcing[i] for i in range(nodes)]
        observations.append([state[i] + obs_rng.gauss(0.0, 0.5) for i in range(nodes)])
        resets.append([False] * nodes)
        events.append(int(event_rng.random() < EVENT_RATE))
    return observations, resets, events


def dataset(seeds, horizon, steps=STEPS):
    groups = []
    for seed in seeds:
        obs, resets, events = episode(seed, steps=steps)
        rows = features(obs, resets, "cim_reset", horizon)
        # rows[3:] correspond to t=3 onward; labels are event[t+1].
        y = events[4:]
        x = rows[3:3 + len(y)]
        if len(x) != len(y):
            raise AssertionError("feature/label alignment mismatch")
        groups.append((x, y))
    return groups


def ap(labels, scores):
    return average_precision(labels, scores)


def run(horizon=1, train_count=120, test_count=120, steps=STEPS, resamples=500):
    if horizon != 1:
        raise ValueError("negative control is explicitly next-step only")
    if train_count < 1 or test_count < 1 or steps < 5 or resamples < 1:
        raise ValueError("counts, steps, and resamples must be positive; steps must be >= 5")
    train_seeds = range(0, train_count)
    test_seeds = range(10000, 10000 + test_count)
    train = dataset(train_seeds, horizon, steps=steps)
    test = dataset(test_seeds, horizon, steps=steps)

    x = [row for rows, labels in train for row in rows]
    y = [label for rows, labels in train for label in labels]
    xt_groups = [rows for rows, labels in test]
    yt_groups = [labels for rows, labels in test]
    xt = [row for rows in xt_groups for row in rows]
    yt = [label for labels in yt_groups for label in labels]

    cim_model = fit_lasso(x, y)
    threshold_model = threshold_fit(x, y)
    mlp_model = mlp_fit(x, y)
    predictions = {
        "cim": predict(cim_model, xt),
        "threshold": threshold_model(xt),
        "mlp": mlp_model(xt),
        "constant_prevalence": [sum(y) / len(y)] * len(yt),
    }
    metrics = {name: {"ap": ap(yt, scores)} for name, scores in predictions.items()}
    prevalence = sum(yt) / len(yt)

    # Prefix offsets map each episode to its flattened prediction slice.
    offsets = []
    cursor = 0
    for labels in yt_groups:
        offsets.append((cursor, cursor + len(labels)))
        cursor += len(labels)

    # Paired episode bootstrap; preserve within-episode temporal dependence.
    rng = random.Random(20261219)
    deltas = {name: [] for name in ("cim", "threshold", "mlp")}
    for _ in range(resamples):
        ids = [rng.randrange(len(test)) for _ in range(len(test))]
        labels = [v for i in ids for v in yt_groups[i]]
        base = ap(labels, [sum(y) / len(y)] * len(labels))
        for name in deltas:
            scores = []
            for i in ids:
                start, end = offsets[i]
                scores.extend(predictions[name][start:end])
            deltas[name].append(ap(labels, scores) - base)

    intervals = {}
    for name, values in deltas.items():
        values.sort()
        intervals[name] = {
            "delta_ap_vs_constant": metrics[name]["ap"] - metrics["constant_prevalence"]["ap"],
            "ci95": [values[int(.025 * (len(values)-1))], values[int(.975 * (len(values)-1))]],
            "valid_resamples": len(values),
        }
    return {
        "protocol": "independent next-step Bernoulli events; disjoint PRNG streams",
        "horizon": 1, "event_rate": EVENT_RATE, "test_prevalence": prevalence,
        "train_episodes": len(train), "test_episodes": len(test),
        "test_rows": len(yt), "metrics": metrics, "paired_bootstrap": intervals,
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))

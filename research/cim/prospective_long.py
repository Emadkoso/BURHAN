"""Fixed prospective synthetic evaluation; see PROTOCOL_V02.md."""
import json
import random
from benchmark import features, fit_lasso, predict, average_precision
from nonlinear_baselines import rows, threshold_fit, mlp_fit
from synthetic import episode, future_labels


def inputs(obs, resets, horizon):
    # Same observed history for all; CIM alone adds its recurrent state.
    n = len(obs[0])
    current = rows(obs, resets, horizon)
    cim = features(obs, resets, "cim_reset", horizon)
    common, augmented = [], []
    for t in range(3, len(current)):
        lag = []
        for k in range(1, 4):
            lag += list(obs[t-k]) + list(map(float, resets[t-k]))
        common.append(current[t] + lag)
        augmented.append(current[t] + lag + cim[t][n:2*n])
    return common, augmented


def dataset(seeds, horizon):
    groups = []
    for seed in seeds:
        o, r, f = episode(seed, steps=150, nodes=3)
        x, z = inputs(o, r, horizon)
        y = list(map(int, future_labels(f, horizon)[3:]))
        assert len(x) == len(z) == len(y)
        groups.append((x, z, y))
    return groups


def run(horizon):
    train = dataset(range(20), horizon)
    test = dataset(range(2000, 2040), horizon)
    x = [v for a, b, c in train for v in a]
    z = [v for a, b, c in train for v in b]
    y = [v for a, b, c in train for v in c]
    model = fit_lasso(z, y)
    threshold = threshold_fit(x, y)
    mlp = mlp_fit(x, y)
    groups = []
    for a, b, c in test:
        groups.append((c, {"cim": predict(model, b),
                           "threshold": threshold(a), "mlp": mlp(a)}))

    def metrics(ids):
        labels = [v for i in ids for v in groups[i][0]]
        result = {}
        for name in ("cim", "threshold", "mlp"):
            scores = [v for i in ids for v in groups[i][1][name]]
            result[name] = {"ap": average_precision(labels, scores),
                            "mse": sum((a-b)**2 for a,b in zip(labels,scores))/len(labels)}
        return result

    full = metrics(range(len(groups)))
    rng = random.Random(20261219)
    deltas = {name: [] for name in ("threshold", "mlp")}
    for _ in range(500):
        m = metrics(rng.choices(range(len(groups)), k=len(groups)))
        for name in deltas:
            if m["cim"]["ap"] is not None and m[name]["ap"] is not None:
                deltas[name].append(m["cim"]["ap"]-m[name]["ap"])
    intervals = {}
    for name, values in deltas.items():
        values.sort()
        intervals[name] = {
            "delta_ap": None if full["cim"]["ap"] is None else full["cim"]["ap"]-full[name]["ap"],
            "ci95": [values[int(.025*(len(values)-1))], values[int(.975*(len(values)-1))]] if values else None,
            "valid_resamples": len(values)}
    return {"prevalence": sum(v for g in groups for v in g[0]) / sum(len(g[0]) for g in groups), "episodes": len(groups), "rows": sum(len(g[0]) for g in groups),
            "metrics": full, "paired_bootstrap": intervals}


if __name__ == "__main__":
    print(json.dumps({str(h): run(h) for h in (15, 20, 30, 50)}, indent=2))

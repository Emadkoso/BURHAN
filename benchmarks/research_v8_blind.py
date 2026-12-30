"""Blind synthetic evaluation for V8. Run: python -m benchmarks.research_v8_blind
Predeclared seeds and regimes; test labels are never passed to search.
Synthetic results do not establish real-world scientific validity.
"""
import json
import random
from burhan_research_v8 import search, evaluate, Model, loss

SEEDS = tuple(range(1000, 1020))
REGIMES = ("linear", "quadratic", "interaction", "noise", "shift")

def dataset(seed, regime):
    rng = random.Random(seed)
    rows = []
    for i in range(240):
        x, z = rng.uniform(-2, 2), rng.uniform(-2, 2)
        noise = rng.gauss(0, 0.15)
        y = {"linear": 2*x-z, "quadratic": x*x,
             "interaction": x*z, "noise": 0.0,
             "shift": (2*x if i < 180 else -2*x)}[regime] + noise
        rows.append({"x": x, "z": z, "y": y})
    return rows[:120], rows[120:180], rows[180:]

def run():
    report = []
    for regime in REGIMES:
        wins = 0
        mse_sum = base_sum = 0.0
        for seed in SEEDS:
            train, val, test = dataset(seed, regime)
            result = search(train, val, "y", ("x", "z"), budget=48)
            baseline = Model((), (sum(r["y"] for r in train)/len(train),))
            mse = evaluate(result, test, "y")["test_mse"]
            base = loss(baseline, test, "y")
            wins += mse < base
            mse_sum += mse
            base_sum += base
        report.append({"regime": regime, "seeds": len(SEEDS),
                       "mean_test_mse": mse_sum/len(SEEDS),
                       "mean_baseline_mse": base_sum/len(SEEDS),
                       "wins_vs_mean": wins})
    return report

if __name__ == "__main__":
    print(json.dumps(run(), indent=2))

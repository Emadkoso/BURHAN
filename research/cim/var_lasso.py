"""Sparse VAR baseline on observed forcing and reset channels.
Each output is fitted on the same lagged vector; future channels are recursively
predicted. No future observations are used at inference. Reset scores are not
calibrated probabilities.
"""
from benchmark import fit_lasso, predict, average_precision
from synthetic import episode, future_labels


def vector(obs, resets, t):
    return list(obs[t]) + list(map(float, resets[t]))


def lagrow(history, lags):
    return [v for k in range(lags) for v in history[-1-k]]


def fit(episodes, lags=4, penalty=0.01):
    if lags < 1:
        raise ValueError("positive lag order required")
    x, ys = [], []
    for obs, resets, _ in episodes:
        history = [vector(obs, resets, t) for t in range(len(obs))]
        for t in range(lags, len(history)):
            x.append(lagrow(history[:t], lags))
            ys.append(history[t])
    if not ys:
        raise ValueError("insufficient training data")
    return [fit_lasso(x, list(y), penalty=penalty) for y in zip(*ys)]


def forecast(models, history, horizon, lags=4):
    if horizon < 1 or lags < 1 or len(history) < lags:
        raise ValueError("invalid forecast")
    h = [list(v) for v in history[-lags:]]
    n = len(models)//2
    risks = []
    for _ in range(horizon):
        row = lagrow(h, lags)
        pred = [predict(model, [row])[0] for model in models]
        pred = [max(0.0, v) for v in pred[:n]] + [min(1.0,max(0.0,v)) for v in pred[n:]]
        risks.extend(pred[n:])
        h.append(pred)
    return max(risks)


def run(horizon=10, train_seeds=range(20), test_seeds=range(100,110), steps=150, lags=4):
    train_seeds, test_seeds = list(train_seeds), list(test_seeds)
    if set(train_seeds) & set(test_seeds):
        raise ValueError("episode leakage")
    train = [episode(s, steps=steps) for s in train_seeds]
    models = fit(train, lags)
    scores, labels = [], []
    for seed in test_seeds:
        obs, resets, failures = episode(seed, steps=steps)
        y = future_labels(failures, horizon)
        for t in range(lags-1, len(y)):
            history = [vector(obs, resets, k) for k in range(t-lags+1,t+1)]
            scores.append(forecast(models, history, horizon, lags))
            labels.append(int(y[t]))
    return {"ap": average_precision(labels,scores),
            "mse": sum((a-b)**2 for a,b in zip(labels,scores))/len(labels),
            "n":len(labels), "prevalence":sum(labels)/len(labels)}


if __name__ == "__main__":
    import json
    print(json.dumps({str(h):run(h) for h in (1,5,10)},indent=2))

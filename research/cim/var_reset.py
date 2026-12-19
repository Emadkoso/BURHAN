"""Matched-information recursive VAR-Lasso with observed reset memory.
Exploratory only: future memory is updated from predicted observations/resets.
Scores are not calibrated probabilities. No test-set tuning.
"""
from benchmark import fit_lasso, predict, average_precision, run as direct_run
from synthetic import episode, future_labels
from var_lasso import lagrow


def augment(obs, resets, decay=0.96):
    if not 0 <= decay < 1 or len(obs) != len(resets):
        raise ValueError("invalid inputs")
    mem = [0.0] * len(obs[0])
    rows = []
    for o, r in zip(obs, resets):
        mem = [0.0 if r[i] else decay*mem[i]+o[i] for i in range(len(mem))]
        rows.append(list(o)+list(map(float,r))+mem)
    return rows


def fit(episodes, lags=4, penalty=0.01):
    x, ys = [], []
    for obs, resets, _ in episodes:
        rows = augment(obs, resets)
        for t in range(lags, len(rows)):
            x.append(lagrow(rows[t-lags:t], lags))
            ys.append(rows[t])
    if not ys:
        raise ValueError("insufficient training data")
    return [fit_lasso(x, list(y), penalty=penalty) for y in zip(*ys)]


def forecast(models, history, horizon, lags=4, decay=0.96):
    if horizon < 1 or lags < 1 or len(history) < lags or len(models)%3:
        raise ValueError("invalid forecast")
    n = len(models)//3
    h = [list(v) for v in history[-lags:]]
    risk = 0.0
    for _ in range(horizon):
        row = lagrow(h,lags)
        pred = [predict(model,[row])[0] for model in models]
        obs = [max(0.0,v) for v in pred[:n]]
        reset = [min(1.0,max(0.0,v)) for v in pred[n:2*n]]
        # Soft reset: a modeling choice, not an observed future event.
        mem = [(1-reset[i])*(decay*h[-1][2*n+i]+obs[i]) for i in range(n)]
        h.append(obs+reset+mem)
        risk = max(risk,max(reset))
    return risk


def run(horizon=10, train_seeds=range(20), test_seeds=range(100,110), steps=150, lags=4):
    train_seeds,test_seeds=list(train_seeds),list(test_seeds)
    if set(train_seeds)&set(test_seeds):
        raise ValueError("episode leakage")
    models=fit([episode(s,steps=steps) for s in train_seeds],lags)
    scores, labels=[],[]
    for seed in test_seeds:
        obs,resets,failures=episode(seed,steps=steps)
        rows=augment(obs,resets)
        for t,y in enumerate(future_labels(failures,horizon)):
            if t<lags-1:
                continue
            scores.append(forecast(models,rows[t-lags+1:t+1],horizon,lags))
            labels.append(int(y))
    return {"ap":average_precision(labels,scores),
            "mse":sum((a-b)**2 for a,b in zip(labels,scores))/len(labels),
            "n":len(labels),"prevalence":sum(labels)/len(labels)}


if __name__ == "__main__":
    import json
    print(json.dumps({str(h):run(h) for h in (1,5,10)},indent=2))

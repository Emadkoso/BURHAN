"""Episode-held-out comparison: CIM features vs lagged sparse linear baseline.
Scores are ranking scores, not calibrated probabilities. No tuning on test.
"""
import math
from core import step
from synthetic import episode, future_labels


def features(obs, resets, kind, horizon):
    n = len(obs[0])
    p = [0.0]*n
    mem = [0.0]*n
    w = [[float(j == (i-1)%n) for j in range(n)] for i in range(n)]
    rows = []
    for t, o in enumerate(obs):
        p = step(p, w, o, [0.0]*n, alpha=0.75, beta=0.15, gamma=1.0, threshold=0.03)
        mem = [0.0 if resets[t][i] else 0.96*mem[i]+o[i] for i in range(n)]
        if kind == "cim":
            row = list(o)+p
        elif kind == "cim_reset":
            row = list(o)+p+mem+list(map(float,resets[t]))
        elif kind == "lags":
            row = []
            for lag in range(4):
                k = max(0,t-lag)
                row += list(obs[k])+list(map(float,resets[k]))
        else:
            raise ValueError(kind)
        rows.append(row)
    return rows[:max(0,len(obs)-horizon)]


def fit_lasso(x, y, penalty=0.01, iterations=60):
    # Standardized coordinate descent; unpenalized intercept.
    m = len(y)
    if not m or len(x) != m:
        raise ValueError("invalid training data")
    d = len(x[0])
    means = [sum(row[j] for row in x)/m for j in range(d)]
    scales = [max(1e-8, math.sqrt(sum((row[j]-means[j])**2 for row in x)/m)) for j in range(d)]
    z = [[(row[j]-means[j])/scales[j] for j in range(d)] for row in x]
    intercept = sum(y)/m
    residual = [v-intercept for v in y]
    coef = [0.0]*d
    for _ in range(iterations):
        change = 0.0
        for j in range(d):
            old = coef[j]
            col = [row[j] for row in z]
            rho = sum(col[i]*(residual[i]+old*col[i]) for i in range(m))/m
            norm = sum(v*v for v in col)/m
            new = math.copysign(max(0.0,abs(rho)-penalty),rho)/norm if norm else 0.0
            delta = new-old
            coef[j] = new
            change = max(change,abs(delta))
            for i in range(m):
                residual[i] -= delta*col[i]
        if change < 1e-7:
            break
    return means, scales, intercept, coef


def predict(model, x):
    means, scales, intercept, coef = model
    return [intercept+sum(c*(v-m)/s for c,v,m,s in zip(coef,row,means,scales)) for row in x]


def average_precision(y, scores):
    # Group tied scores to avoid order-dependent AP.
    pairs = sorted(zip(scores,y), reverse=True)
    positives = sum(y)
    if not positives:
        return None
    tp = seen = 0
    ap = 0.0
    i = 0
    while i < len(pairs):
        j = i
        group = 0
        while j < len(pairs) and pairs[j][0] == pairs[i][0]:
            group += pairs[j][1]
            j += 1
        tp += group
        seen = j
        ap += (group/positives)*(tp/seen)
        i = j
    return ap


def run(horizon=10, train_seeds=range(20), test_seeds=range(100,110), steps=150):
    train_seeds, test_seeds = list(train_seeds), list(test_seeds)
    if set(train_seeds) & set(test_seeds):
        raise ValueError("episode leakage")
    result = {}
    for kind in ("cim","cim_reset","lags"):
        def collect(seeds):
            x,y = [],[]
            for seed in seeds:
                obs,resets,failures = episode(seed,steps=steps)
                x.extend(features(obs,resets,kind,horizon)[3:])
                y.extend(map(int,future_labels(failures,horizon)[3:]))
            return x,y
        x,y = collect(train_seeds)
        xt,yt = collect(test_seeds)
        model = fit_lasso(x,y)
        scores = predict(model,xt)
        result[kind] = {"ap":average_precision(yt,scores), "mse":sum((a-b)**2 for a,b in zip(yt,scores))/len(yt), "n":len(yt), "prevalence":sum(yt)/len(yt)}
    return result


if __name__ == "__main__":
    import json
    print(json.dumps({str(h):run(h) for h in (1,5,10)},indent=2))

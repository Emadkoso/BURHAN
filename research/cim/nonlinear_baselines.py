"""Direct horizon classifiers with matched observed history. Exploratory, fixed hyperparameters."""
import math
import random
from benchmark import features, fit_lasso, predict, average_precision
from synthetic import episode, future_labels


def rows(obs, resets, horizon):
    base = features(obs, resets, "cim_reset", horizon)
    # Exclude CIM state: keep observations, reset memory, reset flags only.
    n = len(obs[0])
    return [r[:n]+r[2*n:] for r in base]


def collect(seeds, horizon, steps):
    x,y=[],[]
    for seed in seeds:
        obs,resets,failures=episode(seed,steps=steps)
        x.extend(rows(obs,resets,horizon)[3:])
        y.extend(map(int,future_labels(failures,horizon)[3:]))
    return x,y


def threshold_fit(x,y):
    # Training-only median thresholds; piecewise linear autoregression on current state.
    d=len(x[0])
    thresholds=[sorted(r[j] for r in x)[len(x)//2] for j in range(d)]
    def transform(data):
        return [list(r)+[max(0.,v-t) for v,t in zip(r,thresholds)] for r in data]
    model=fit_lasso(transform(x),y)
    return lambda data: predict(model,transform(data))


def mlp_fit(x,y,epochs=40):
    # Single hidden layer, deterministic SGD, train-only standardization.
    import numpy as np
    rng=np.random.default_rng(42)
    x=np.asarray(x,dtype=float); y=np.asarray(y,dtype=float)
    mu=x.mean(axis=0); sd=np.maximum(x.std(axis=0),1e-8)
    x=(x-mu)/sd
    w=rng.normal(0,0.08,(x.shape[1],16)); b=np.zeros(16)
    v=rng.normal(0,0.08,16); c=0.
    for epoch in range(epochs):
        for ids in np.array_split(rng.permutation(len(x)),max(1,len(x)//64)):
            a=x[ids]; target=y[ids]
            h=np.tanh(a@w+b)
            z=np.clip(h@v+c,-30,30)
            prob=1/(1+np.exp(-z))
            e=(prob-target)/len(ids)
            dh=(e[:,None]*v)*(1-h*h)
            dw=a.T@dh; db=dh.sum(axis=0); dv=h.T@e; dc=e.sum()
            w-=0.02*dw; b-=0.02*db; v-=0.02*dv; c-=0.02*dc
    def infer(data):
        h=np.tanh(((np.asarray(data)-mu)/sd)@w+b)
        return (1/(1+np.exp(-np.clip(h@v+c,-30,30)))).tolist()
    return infer


def run(horizon,train_seeds=range(20),test_seeds=range(100,110),steps=150):
    train_seeds,test_seeds=list(train_seeds),list(test_seeds)
    if set(train_seeds)&set(test_seeds):
        raise ValueError("episode leakage")
    x,y=collect(train_seeds,horizon,steps)
    xt,yt=collect(test_seeds,horizon,steps)
    result={}
    for name,fit in (("threshold_ar",threshold_fit),("mlp",mlp_fit)):
        scores=fit(x,y)(xt)
        result[name]={"ap":average_precision(yt,scores),
                      "mse":sum((a-b)**2 for a,b in zip(yt,scores))/len(yt),
                      "n":len(yt)}
    return result

if __name__=="__main__":
    import json
    print(json.dumps({str(h):run(h) for h in (1,5,10)},indent=2))

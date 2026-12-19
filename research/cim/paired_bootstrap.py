"""Paired episode bootstrap of AP differences; exploratory fixed models."""
import random
from benchmark import features, fit_lasso, predict, average_precision
from nonlinear_baselines import collect, threshold_fit, mlp_fit, rows
from synthetic import episode, future_labels

def run(horizon, train_seeds=range(20), test_seeds=range(100,110), steps=150, repeats=500):
    train_seeds,test_seeds=list(train_seeds),list(test_seeds)
    if set(train_seeds)&set(test_seeds):
        raise ValueError("episode leakage")
    x,y=[],[]
    for seed in train_seeds:
        o,r,f=episode(seed,steps=steps)
        x.extend(features(o,r,"cim_reset",horizon)[3:])
        y.extend(map(int,future_labels(f,horizon)[3:]))
    model=fit_lasso(x,y)
    bx,by=collect(train_seeds,horizon,steps)
    baselines={"threshold_ar":threshold_fit(bx,by),"mlp":mlp_fit(bx,by)}
    groups=[]
    for seed in test_seeds:
        o,r,f=episode(seed,steps=steps)
        labels=list(map(int,future_labels(f,horizon)[3:]))
        scores={"cim_reset":predict(model,features(o,r,"cim_reset",horizon)[3:])}
        xx=rows(o,r,horizon)[3:]
        scores.update({name:fn(xx) for name,fn in baselines.items()})
        groups.append((labels,scores))
    def diff(ids,name):
        yy=[]; a=[]; b=[]
        for i in ids:
            labels,s=groups[i]
            yy.extend(labels); a.extend(s["cim_reset"]); b.extend(s[name])
        aa=average_precision(yy,a); bb=average_precision(yy,b)
        return None if aa is None or bb is None else aa-bb
    rng=random.Random(20261219)
    samples=[rng.choices(range(len(groups)),k=len(groups)) for _ in range(repeats)]
    result={}
    for name in baselines:
        vals=sorted(v for ids in samples if (v:=diff(ids,name)) is not None)
        result[name]={"delta_ap":diff(range(len(groups)),name),
                      "ci95":[vals[int(.025*(len(vals)-1))],vals[int(.975*(len(vals)-1))]] if vals else None,
                      "valid_resamples":len(vals)}
    return result

if __name__=="__main__":
    import json
    print(json.dumps({str(h):run(h) for h in (1,5,10)},indent=2))

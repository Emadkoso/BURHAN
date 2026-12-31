"""V40 evaluation: reused tasks plus new exploratory cases, not blind."""
import json, random, math
from research.v35_counterexample_synthesis import Config, Evidence, audit, answer
from research.v37_generalization import tasks
from research.v40_portfolio import Portfolio

def run():
    empty=Portfolio()
    assert empty.discover() is None
    assert empty.status=="INSUFFICIENT_EVIDENCE"
    tiny=Portfolio(Config(max_evaluations=1))
    tiny.observe(Evidence(0,0))
    assert tiny.discover() is None
    cases=dict(tasks())
    cases.update({"new_abs_shift":lambda x:abs(x-1.5),
                  "new_cos_product":lambda x:math.cos(x)*x,
                  "new_log_shift":lambda x:math.log(2+x*x)})
    results=[]
    for name,f in cases.items():
        e=Portfolio(Config(max_evaluations=20000,seed=35))
        for i in range(-8,9):
            x=i/4
            e.observe(Evidence(x,f(x)))
        e.discover()
        assert e.evaluations<=e.config.max_evaluations
        assert audit(e,[Evidence(0,f(0))])["status"]=="DATA_OVERLAP"
        rng=random.Random(4001)
        test=[Evidence(x,f(x)) for x in [rng.uniform(-3,3) for _ in range(40)]]
        results.append(dict(task=name,evaluations=e.evaluations,**audit(e,test)))
    print(json.dumps(results,indent=2,allow_nan=False))
    print("Exploratory evaluation; not independent blind evidence.")
if __name__=="__main__": run()

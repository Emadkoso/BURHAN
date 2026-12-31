"""Compare V39 on reused tasks; not a blind evaluation."""
import json, random
from research.v35_counterexample_synthesis import Burhan, Config, Evidence, audit, answer
from research.v38_adaptive import Adaptive
from research.v39_compositional import Compositional
from research.v37_generalization import tasks

def run():
    results=[]
    e=Compositional()
    assert e.discover() is None
    for x in range(-3,4): e.observe(Evidence(x,x*x))
    e.discover()
    assert e.evaluations <= e.config.max_evaluations
    assert audit(e,[Evidence(0,0)])["status"]=="DATA_OVERLAP"
    e.observe(Evidence(10,999))
    assert answer(e,2)["status"]=="REVISION_REQUIRED"
    for name,f in tasks().items():
        for cls in (Burhan,Adaptive,Compositional):
            e=cls(Config(max_evaluations=20000,seed=35))
            for i in range(-8,9):
                x=i/4
                e.observe(Evidence(x,f(x)))
            e.discover()
            rng=random.Random(3701)
            test=[Evidence(x,f(x)) for x in [rng.uniform(-3,3) for _ in range(40)]]
            results.append(dict(task=name,version=cls.__name__,evaluations=e.evaluations,**audit(e,test)))
            assert e.evaluations<=e.config.max_evaluations
    print(json.dumps(results,indent=2,allow_nan=False))
    print("Reused benchmark: not independent blind evidence.")
if __name__=="__main__": run()

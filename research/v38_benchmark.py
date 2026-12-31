"""Research comparison; reused V37 tasks are not an independent blind test."""
import json, random
from research.v35_counterexample_synthesis import Burhan, Config, Evidence, audit, answer
from research.v36_composition import Composition
from research.v37_generalization import tasks
from research.v38_adaptive import Adaptive

def run():
    results=[]
    for name,f in tasks().items():
        for cls in (Burhan,Composition,Adaptive):
            e=cls(Config(max_evaluations=20000,seed=35))
            for i in range(-8,9):
                x=i/4
                e.observe(Evidence(x,f(x)))
            e.discover()
            rng=random.Random(3701)
            test=[Evidence(x,f(x)) for x in [rng.uniform(-3,3) for _ in range(40)]]
            results.append(dict(task=name,version=cls.__name__,evaluations=e.evaluations,**audit(e,test)))
            assert e.evaluations<=20000
    print(json.dumps(results,indent=2,allow_nan=False))
    print("Reused tasks and test points: not independently blinded.")
    return results

def checks():
    e=Adaptive()
    assert e.discover() is None
    for x in range(-3,4):
        e.observe(Evidence(x,x*x))
    e.discover()
    assert e.model is not None
    assert e.evaluations<=e.config.max_evaluations
    assert audit(e,[Evidence(0,0)])["status"]=="DATA_OVERLAP"
    e.observe(Evidence(10,999))
    assert e.status=="REVISION_REQUIRED"
    assert answer(e,2)["status"]=="REVISION_REQUIRED"
    print("V38 safety checks passed")

if __name__=="__main__":
    checks()
    run()

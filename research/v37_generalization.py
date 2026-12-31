"""V37: frozen V35/V36 comparison on new tasks. Not an independent blind test."""
import json, math, random
from research.v35_counterexample_synthesis import Burhan, Config, Evidence, audit
from research.v36_composition import Composition

def tasks():
    return {
        "shifted_rational": lambda x: 1/(x*x+2),
        "scaled_rational": lambda x: x/(x*x+1),
        "nested": lambda x: (x*x+1)/(x*x+2),
        "mixed": lambda x: abs(x)+math.sin(x),
        "oscillatory": lambda x: math.sin(2*x),
        "quartic": lambda x: x**4-2*x*x+1,
        "logarithmic": lambda x: math.log(x*x+1),
        "composed": lambda x: math.cos(x*x),
    }

def run():
    results=[]
    for name, f in tasks().items():
        for cls in (Burhan, Composition):
            engine=cls(Config(max_evaluations=20000, seed=35))
            for i in range(-8,9):
                x=i/4
                engine.observe(Evidence(x,f(x)))
            engine.discover()
            rng=random.Random(3701)
            test=[Evidence(x,f(x)) for x in [rng.uniform(-3,3) for _ in range(40)]]
            result=audit(engine,test)
            results.append(dict(task=name,version=cls.__name__,evaluations=engine.evaluations,**result))
    print(json.dumps(results,indent=2,allow_nan=False))
    print("New benchmark, not independently blinded; failures are reported, not suppressed.")
    return results

if __name__=="__main__":
    run()

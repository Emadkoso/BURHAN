"""V30 research: bounded program synthesis benchmark, not general intelligence.
Tasks are synthetic and public; a separate hidden evaluator is required for blind claims.
"""
from itertools import product
import random

OPS = ("add", "sub", "mul")

def evaluate(expr, x):
    if expr == "x":
        return x
    if isinstance(expr, int):
        return expr
    op, a, b = expr
    a, b = evaluate(a, x), evaluate(b, x)
    return {"add": lambda: a+b, "sub": lambda: a-b,
            "mul": lambda: a*b}[op]()

def candidates():
    # Bounded grammar: one binary operation, then one more composition.
    atoms = ("x", -2, -1, 0, 1, 2)
    yield from atoms
    first = [(op,a,b) for op,a,b in product(OPS, atoms, atoms)]
    yield from first
    for op,a,b in product(OPS, first, atoms):
        yield (op,a,b)
        yield (op,b,a)

def fit(examples, budget=5000):
    if not examples or budget < 1:
        return None, 0
    for n, expr in enumerate(candidates(), 1):
        if n > budget:
            break
        if all(evaluate(expr,x)==y for x,y in examples):
            return expr, n
    return None, min(budget, sum(1 for _ in candidates()))

def score(expr, cases):
    if expr is None or not cases:
        return 0.0
    return sum(evaluate(expr,x)==y for x,y in cases)/len(cases)

def run(seed=30):
    rng = random.Random(seed)
    tasks = [("add", "x", 2), ("mul", "x", "x"),
             ("add", ("mul","x","x"), 1)]
    results = []
    for target in tasks:
        xs = rng.sample(range(-8,9), 6)
        train = [(x,evaluate(target,x)) for x in xs]
        test = [(x,evaluate(target,x)) for x in range(20,30)]
        expr, cost = fit(train)
        results.append({"target":repr(target),"candidate":repr(expr),
                        "evaluations":cost,"holdout_accuracy":score(expr,test)})
    return results

if __name__ == "__main__":
    import json
    print(json.dumps(run(), indent=2))

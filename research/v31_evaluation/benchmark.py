"""V31: reproducible public evaluation, NOT an independent blind benchmark."""
import json
import random
from research.v30_discovery import benchmark as v30

def random_fit(examples, budget, seed):
    pool = list(v30.candidates())
    random.Random(seed).shuffle(pool)
    for n, expr in enumerate(pool[:budget], 1):
        if all(v30.evaluate(expr, x) == y for x, y in examples):
            return expr, n
    return None, min(budget, len(pool))

def run(seed=31, budget=5000):
    rng = random.Random(seed)
    # Public targets: includes one out-of-grammar case.
    targets = [
        ("add", "x", 2),
        ("mul", "x", "x"),
        ("sub", ("mul", "x", "x"), 1),
        ("mul", ("mul", "x", "x"), "x"),
    ]
    rows = []
    for i, target in enumerate(targets):
        xs = rng.sample(range(-8, 9), 6)
        train = [(x, v30.evaluate(target, x)) for x in xs]
        test = [(x, v30.evaluate(target, x)) for x in range(20, 30)]
        a, ac = v30.fit(train, budget)
        b, bc = random_fit(train, budget, seed + i)
        rows.append({"target": repr(target),
                     "ordered_accuracy": v30.score(a, test),
                     "random_accuracy": v30.score(b, test),
                     "ordered_evaluations": ac, "random_evaluations": bc})
    return {"seed": seed, "budget": budget, "tasks": rows,
            "limitation": "Public synthetic tasks; same grammar; not blind or evidence of superintelligence."}

if __name__ == "__main__":
    print(json.dumps(run(), indent=2))

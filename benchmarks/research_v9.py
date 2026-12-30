"""Independent seed evaluation of synthetic concept discovery."""
import json
from burhan_research_v9 import World, explore, Discovery

def run():
    results = []
    for seed in range(20):
        train = explore(World(seed * 3), 300, seed * 3 + 100)
        val = explore(World(seed * 3 + 1), 150, seed * 3 + 101)
        test = explore(World(seed * 3 + 2), 150, seed * 3 + 102)
        model = Discovery().fit(train, val)
        results.append({"seed": seed, "test_error": model.evaluate(test),
                        "cuts": model.model.concept.cuts,
                        "validation_error": model.history[-1]["validation_error"]})
    return {"scope": "synthetic sensor world only", "runs": results,
            "mean_test_error": sum(r["test_error"] for r in results)/len(results)}

if __name__ == "__main__":
    print(json.dumps(run(), indent=2))

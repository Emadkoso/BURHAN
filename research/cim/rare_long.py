"""Rare-event stress test. Frozen CIM; threshold changed only in generator."""
import json
import math
import random
import prospective_long as experiment

def rare_episode(seed, steps=150, nodes=3):
    rng = random.Random(seed)
    load = [0.0]*nodes
    delayed = [0.0]*nodes
    observations, resets, failures = [], [], []
    for t in range(steps):
        forcing = [max(0.0, rng.gauss(0.12, 0.13)) for _ in range(nodes)]
        new = [max(0.0, 0.91*load[i] + 0.12*delayed[(i-1)%nodes]
                   + forcing[i]**2 + 0.025*math.sin(t/13)) for i in range(nodes)]
        delayed, load = load, new
        failed = [v > 1.40 for v in load]
        obs = [max(0.0, forcing[i]+rng.gauss(0, 0.035)) for i in range(nodes)]
        observations.append(obs)
        resets.append(failed)
        failures.append(any(failed))
        load = [0.08 if failed[i] else load[i] for i in range(nodes)]
    return observations, resets, failures

if __name__ == "__main__":
    experiment.episode = rare_episode
    print(json.dumps({str(h): experiment.run(h) for h in (15,20,30,50)}, indent=2))

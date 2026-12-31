"""Paired pilot: identical questions, standalone vs BURHAN. No automatic verdict."""
import json
import random
from pathlib import Path
from experiments.cerebras_burhan_pilot import cerebras
from experiments.gemini_burhan_pilot import QUESTIONS
from burhan.universal_agent import UniversalAgentBrain

def main():
    rows, blind, key = [], [], []
    rng = random.Random(20270101)
    for i, q in enumerate(QUESTIONS, 1):
        baseline = cerebras([{"role":"user","content":q}])
        agent = UniversalAgentBrain(model=cerebras, max_tool_calls=0)
        result = agent.run(q)
        integrated = result["response"]
        rows.append({"id":i,"question":q,"baseline":baseline,"burhan":integrated,
                     "model_calls":result["model_calls"],"tool_events":result["tool_events"]})
        pair = [("standalone", baseline), ("burhan", integrated)]
        rng.shuffle(pair)
        blind.append({"id":i,"question":q,"A":pair[0][1],"B":pair[1][1]})
        key.append({"id":i,"A":pair[0][0],"B":pair[1][0]})
    for name, obj in [("paired-results", rows), ("blind-review", blind), ("blind-key", key)]:
        Path(name+".json").write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Completed paired pilot; independent scoring required.")
if __name__ == "__main__":
    main()

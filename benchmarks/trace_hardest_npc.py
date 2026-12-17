#!/usr/bin/env python3
"""Re-run the unchanged hardest-world environment and retain four NPC decision traces.

This is a diagnostic companion; it does not modify hardest_test.py or its rules.
"""
import argparse
import json
import shutil
import tempfile
from pathlib import Path

from hardest_test import Env, HAZ_DMG, MAX_E
from sentience.brain import NPCBrain
from sentience.types import ACTION_DELTAS, BudgetConfig, CellPerception, SignClaim, WorldObservation


def observation_for(env):
    cells = []
    for coord, tile in env.visible().items():
        kwargs = {}
        if tile == "sign":
            kind, target, source = env.signs[coord]
            kwargs = {
                "sign_claim": SignClaim(kind, target[0], target[1]),
                "sign_source": source,
            }
        if tile == "hazard" and coord == env.pos:
            kwargs["hazard_damage"] = HAZ_DMG
        cells.append(CellPerception(x=coord[0], y=coord[1], tile_type=tile, **kwargs))
    return WorldObservation(
        step=env.step_i,
        position=env.pos,
        energy=env.energy,
        max_energy=MAX_E,
        visible_cells=cells,
        last_action_event=env.last_event,
        last_damage=env.last_damage,
        active_goal=None,
        has_key=env.has_key,
        scenario_name="hardest_test_trace",
    )


def run_seed(seed, max_nodes, log_path):
    env = Env(seed)
    brain = NPCBrain(
        ticks_per_game_day=86400,
        seed=seed,
        max_energy=MAX_E,
        budget=BudgetConfig(max_nodes_expanded_per_tick=max_nodes or 10**6),
        decision_log_path=str(log_path),
    )
    while not env.done:
        command = brain.step(observation_for(env))
        env.act(ACTION_DELTAS[command.action])
    return {
        "seed": seed,
        "success": env.reached,
        "dead": env.dead,
        "timeout": not env.reached and not env.dead,
        "steps": env.step_i,
        "hazard_hits": env.hazard_hits,
        "remaining_energy": round(env.energy, 3),
        "trace_file": log_path.name,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, default=60)
    parser.add_argument("--max-nodes", type=int, default=200)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()

    output = Path(args.output_dir)
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="sentience-hardest-traces-") as tmp:
        temp = Path(tmp)
        results = []
        for seed in range(args.seeds):
            log_path = temp / f"seed-{seed:02d}.jsonl"
            results.append(run_seed(seed, args.max_nodes, log_path))

        failures = [r for r in results if not r["success"]]
        successes = [r for r in results if r["success"]]
        selected = failures[:3] + successes[:1]
        for result in selected:
            source = temp / result["trace_file"]
            destination = output / result["trace_file"]
            shutil.copy2(source, destination)

        report = {
            "seeds": args.seeds,
            "max_nodes": args.max_nodes,
            "selected_reason": "first three failing seeds and first successful seed",
            "selected": selected,
            "overall": {
                "success": sum(r["success"] for r in results),
                "deaths": sum(r["dead"] for r in results),
                "timeouts": sum(r["timeout"] for r in results),
                "hazard_hits_mean": round(
                    sum(r["hazard_hits"] for r in results) / max(1, len(results)), 3
                ),
            },
        }
        (output / "trace-index.json").write_text(
            json.dumps(report, indent=2), encoding="utf-8"
        )
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

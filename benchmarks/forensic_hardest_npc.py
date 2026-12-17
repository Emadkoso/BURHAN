#!/usr/bin/env python3
"""Forensic replay of every SENTIENCE failure in the unchanged hardest NPC benchmark."""
import argparse
import json
from pathlib import Path

from hardest_test import Env, HAZ_DMG, MAX_E
from sentience.brain import NPCBrain
from sentience.types import ACTION_DELTAS, BudgetConfig, CellPerception, SignClaim, TileType, WorldObservation


def make_observation(env):
    cells = []
    visible = env.visible()
    for (x, y), tile in visible.items():
        extra = {}
        if tile == "sign":
            kind, target, source = env.signs[(x, y)]
            extra = {"sign_claim": SignClaim(kind, target[0], target[1]), "sign_source": source}
        if tile == "hazard" and (x, y) == env.pos:
            extra["hazard_damage"] = HAZ_DMG
        cells.append(CellPerception(x=x, y=y, tile_type=tile, **extra))
    obs = WorldObservation(
        step=env.step_i, position=env.pos, energy=env.energy, max_energy=MAX_E,
        visible_cells=cells, last_action_event=env.last_event,
        last_damage=env.last_damage, active_goal=None, has_key=env.has_key,
        scenario_name="hardest_test_forensics",
    )
    return obs, visible


def safe_dist(brain, obs, cell):
    return brain.navigator.safe_distance(
        obs.position, cell, brain.beliefs, has_key=obs.has_key,
        max_cost=max(0.0, obs.energy),
    )


def classify(trace):
    row = trace[-1]
    meaningful_modes = {"GAMBLE", "EXPLORE", "WIN", "SEED", "DIGNITY", "SURVIVE_CACHE"}
    mode_at_death = next((r["mode"] for r in reversed(trace) if r["mode"] in meaningful_modes), row["mode"])
    for candidate in reversed(trace[-8:]):
        if (
            candidate["nearest_visible_cache_distance"] is not None
            and candidate["nearest_visible_cache_distance"] <= candidate["energy"] - 2
            and candidate["selected_goal_kind"] != "cache"
        ):
            return mode_at_death, "CACHE_VISIBLE_IGNORED"
    if row["nearest_known_cache_distance"] is not None and row["nearest_known_cache_distance"] > row["energy"] - 2:
        return mode_at_death, "CACHE_TOO_FAR"
    if mode_at_death == "DIGNITY":
        return mode_at_death, "DIGNITY"
    if mode_at_death == "GAMBLE" and row["known_cache_count"] == 0 and row["visible_cache_count"] == 0:
        return mode_at_death, "GAMBLE_BLIND"
    exhausted = [
        r for r in trace[-12:]
        if r["energy"] >= 5 and r["reachable_frontier_count"] == 0
        and r["ticks_since_last_new_cell_revealed"] >= 5
    ]
    if len(exhausted) >= 3:
        return mode_at_death, "EXPLORE_EXHAUSTED"
    if mode_at_death == "GAMBLE":
        return mode_at_death, "GAMBLE_BLIND"
    return mode_at_death, "EXPLORE_EXHAUSTED"


def run_seed(seed, max_nodes, output):
    env = Env(seed)
    brain = NPCBrain(
        ticks_per_game_day=86400, seed=seed, max_energy=MAX_E,
        budget=BudgetConfig(max_nodes_expanded_per_tick=max_nodes or 10**6),
    )
    trace = []
    seen_cells = set()
    known_cache_count = 0
    last_cache_step = 0
    last_new_cell_step = 0

    while not env.done:
        obs, visible = make_observation(env)
        new_cells = set(visible) - seen_cells
        if new_cells:
            last_new_cell_step = env.step_i
        seen_cells.update(visible)

        visible_caches = sorted(c for c, tile in visible.items() if tile == "cache")
        command = brain.step(obs)
        known_caches = sorted(brain.beliefs.special_coords[TileType.CACHE.value])
        if len(known_caches) > known_cache_count:
            known_cache_count = len(known_caches)
            last_cache_step = env.step_i

        known_distances = [safe_dist(brain, obs, c) for c in known_caches]
        visible_distances = [safe_dist(brain, obs, c) for c in visible_caches]
        known_distances = [d for d in known_distances if d is not None]
        visible_distances = [d for d in visible_distances if d is not None]
        candidates = brain._gamble_frontier_candidates(obs, limit=5)
        mode = "GAMBLE" if brain._gamble_active else brain._resource_strategy
        selected_goal_kind = brain._active_goal.kind if brain._active_goal else command.subgoal
        row = {
            "step": env.step_i,
            "mode": mode,
            "energy": obs.energy,
            "position": list(obs.position),
            "action": command.action.value,
            "reason": command.intent_reason,
            "target": list(command.target) if command.target else None,
            "selected_goal_kind": selected_goal_kind,
            "selected_goal_cell": list(brain._active_goal.cell) if brain._active_goal else None,
            "known_cache_count": len(known_caches),
            "visible_cache_count": len(visible_caches),
            "nearest_known_cache_distance": min(known_distances) if known_distances else None,
            "nearest_visible_cache_distance": min(visible_distances) if visible_distances else None,
            "steps_since_last_cache_discovery": env.step_i - last_cache_step,
            "ticks_since_last_new_cell_revealed": env.step_i - last_new_cell_step,
            "reachable_frontier_count": len(candidates),
            "frontier_score_top3": [
                {"score": item[0], "path_len": item[1], "cell": list(item[2])}
                for item in candidates[:3]
            ],
            "gamble_burst_remaining": brain._gamble_burst_remaining,
            "consecutive_wait_count": brain._consecutive_wait_count,
            "safe_dist_to_nearest_cache": brain._safe_dist_to_nearest_cache,
            "reserve_used": brain._resource_reserve,
            "cache_feasible": brain._cache_feasible,
            "win_feasible": brain._win_feasible,
            "anti_freeze_triggered": brain._anti_freeze_triggered,
            "visible_cells_count": len(visible),
            "new_cells_revealed": len(new_cells),
        }
        trace.append(row)
        env.act(ACTION_DELTAS[command.action])

    result = {
        "seed": seed, "success": env.reached, "dead": env.dead,
        "timeout": not env.reached and not env.dead, "steps": env.step_i,
        "hazard_hits": env.hazard_hits, "remaining_energy": env.energy,
    }
    if env.dead and trace:
        death_row = dict(trace[-1])
        death_mode, death_classification = classify(trace)
        death_row["mode_at_death"] = death_mode
        death_row["death_classification"] = death_classification
        result["death_classification"] = death_classification
        result["death_mode"] = death_mode
        result["energy_at_last_decision"] = death_row["energy"]
        (output / f"death-seed-{seed:02d}.jsonl").write_text(
            "".join(json.dumps(item, sort_keys=True) + "\n" for item in trace),
            encoding="utf-8",
        )
        result["trace_file"] = f"death-seed-{seed:02d}.jsonl"
        result["death_row"] = death_row
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, default=60)
    parser.add_argument("--max-nodes", type=int, default=200)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    output = Path(args.output_dir)
    output.mkdir(parents=True, exist_ok=True)

    results = [run_seed(seed, args.max_nodes, output) for seed in range(args.seeds)]
    deaths = [r for r in results if r["dead"]]
    counts = {}
    for row in deaths:
        key = row["death_classification"]
        counts[key] = counts.get(key, 0) + 1
    report = {
        "benchmark": "unchanged benchmarks/hardest_test.py environment and rules",
        "seeds": args.seeds,
        "max_nodes": args.max_nodes,
        "successes": sum(r["success"] for r in results),
        "deaths": len(deaths),
        "timeouts": sum(r["timeout"] for r in results),
        "hazard_hits_mean": round(sum(r["hazard_hits"] for r in results) / max(1, len(results)), 3),
        "death_classification_counts": counts,
        "per_seed_results": results,
    }
    (output / "death-classification-report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True), encoding="utf-8"
    )
    print(json.dumps({k: v for k, v in report.items() if k != "per_seed_results"}, indent=2))


if __name__ == "__main__":
    main()

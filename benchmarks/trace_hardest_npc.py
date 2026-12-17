#!/usr/bin/env python3
"""Forensic replay of all failures in the unchanged hardest-world benchmark.

This companion instruments decision traces only. It does not modify
hardest_test.py, its environment, seeds, budgets, or hazard thresholds.
"""
import argparse
import json
import math
import shutil
import tempfile
from collections import Counter
from pathlib import Path

from hardest_test import Env, HAZ_DMG, MAX_E
from sentience.brain import NPCBrain
from sentience.types import ACTION_DELTAS, BudgetConfig, CellPerception, SignClaim, WorldObservation


def observation_for(env):
    cells = []
    visible = env.visible()
    for coord, tile in visible.items():
        kwargs = {}
        if tile == "sign":
            kind, target, source = env.signs[coord]
            kwargs = {"sign_claim": SignClaim(kind, target[0], target[1]), "sign_source": source}
        if tile == "hazard" and coord == env.pos:
            kwargs["hazard_damage"] = HAZ_DMG
        cells.append(CellPerception(x=coord[0], y=coord[1], tile_type=tile, **kwargs))
    return WorldObservation(
        step=env.step_i, position=env.pos, energy=env.energy, max_energy=MAX_E,
        visible_cells=cells, last_action_event=env.last_event, last_damage=env.last_damage,
        active_goal=None, has_key=env.has_key, scenario_name="hardest_test_forensics",
    )


def _classify(rows):
    if not rows:
        return "EXPLORE_EXHAUSTED"
    last = rows[-1]
    active = next(
        (row for row in reversed(rows) if str(row.get("mode") or row.get("strategy") or "").upper() != "EMERGENCY"),
        last,
    )
    active_mode = str(active.get("mode") or active.get("strategy") or "").upper()
    if active_mode == "DIGNITY" or str(active.get("reason", "")).startswith("dignity"):
        return "DIGNITY"

    # A cache seen only after the remaining energy falls below its direct
    # Manhattan distance is late discovery, not a cache-visible override miss.
    recent_visible = []
    for row in rows[-5:]:
        pos = row.get("forensic_position")
        energy = row.get("forensic_energy_before")
        for cache in row.get("forensic_visible_caches", []):
            if pos is not None and energy is not None:
                dist = abs(cache[0] - pos[0]) + abs(cache[1] - pos[1])
                recent_visible.append((dist, float(energy), row, cache))
    if recent_visible:
        reachable = [(d, e, r, c) for d, e, r, c in recent_visible if e >= d + 2]
        if reachable:
            d, e, row, cache = min(reachable, key=lambda item: item[0])
            delta = ACTION_DELTAS.get(row.get("forensic_action"))
            pos = tuple(row["forensic_position"])
            next_pos = (pos[0] + delta[0], pos[1] + delta[1]) if delta else pos
            if abs(cache[0] - next_pos[0]) + abs(cache[1] - next_pos[1]) >= d:
                return "CACHE_VISIBLE_IGNORED"
        else:
            return "CACHE_TOO_FAR"

    known_dist = last.get("safe_dist_to_nearest_cache")
    energy = float(last.get("forensic_energy_before", last.get("energy", 0.0)))
    if known_dist is not None and float(known_dist) > max(0.0, energy - 1.0):
        return "CACHE_TOO_FAR"
    if active_mode == "GAMBLE":
        return "GAMBLE_BLIND"
    if active_mode == "SURVIVE_CACHE":
        return "CACHE_TOO_FAR"
    return "EXPLORE_EXHAUSTED"

def _augment_trace(log_path, snapshots):
    if not log_path.exists():
        return []
    rows = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    last_cache_step = None
    last_map_version = None
    last_new_cell_step = None
    for i, row in enumerate(rows):
        snap = snapshots[min(i, len(snapshots) - 1)] if snapshots else {}
        row["forensic_position"] = snap.get("position")
        row["forensic_energy_before"] = snap.get("energy_before")
        row["forensic_visible_caches"] = snap.get("visible_caches", [])
        row["forensic_action"] = snap.get("action")
        row["forensic_visible_cell_count"] = snap.get("visible_cell_count", 0)
        row["forensic_new_cells_revealed"] = snap.get("new_cells_revealed", 0)
        row["forensic_new_caches_discovered"] = snap.get("new_caches_discovered", [])
        count = row.get("caches_discovered")
        if count is not None and (last_cache_step is None or count > rows[max(0, i-1)].get("caches_discovered", 0)):
            last_cache_step = row.get("step", i)
        version = row.get("map_version")
        if version is not None and version != last_map_version:
            last_new_cell_step = row.get("step", i)
        last_map_version = version
        row["steps_since_last_cache_discovery"] = (
            (row.get("step", i) - last_cache_step) if last_cache_step is not None else None
        )
        row["ticks_since_last_new_cell_revealed"] = (
            (row.get("step", i) - last_new_cell_step) if last_new_cell_step is not None else None
        )
    log_path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    return rows


def run_seed(seed, max_nodes, log_path):
    env = Env(seed)
    brain = NPCBrain(
        ticks_per_game_day=86400, seed=seed, max_energy=MAX_E,
        budget=BudgetConfig(max_nodes_expanded_per_tick=max_nodes or 10**6),
        decision_log_path=str(log_path),
    )
    snapshots = []
    known_cells = set()
    seen_caches = set()
    cache_discovery_steps = []
    total_new_cells = 0
    gross_energy_spent = 0.0
    while not env.done:
        visible = env.visible()
        newly_revealed = set(visible) - known_cells
        known_cells.update(visible)
        newly_seen_caches = {c for c, tile in visible.items() if tile == "cache"} - seen_caches
        if newly_seen_caches:
            cache_discovery_steps.extend([env.step_i] * len(newly_seen_caches))
            seen_caches.update(newly_seen_caches)
        total_new_cells += len(newly_revealed)
        energy_before = env.energy
        command = brain.step(observation_for(env))
        action = command.action
        snapshots.append({
            "position": list(env.pos), "energy_before": energy_before,
            "visible_caches": [list(c) for c, tile in visible.items() if tile == "cache"],
            "visible_cell_count": len(visible),
            "new_cells_revealed": len(newly_revealed),
            "new_caches_discovered": [list(c) for c in sorted(newly_seen_caches)],
            "action": action,
        })
        env.act(ACTION_DELTAS[action])
        if env.last_event in ("moved", "hazard", "collected_cache", "picked_key", "goal_reached"):
            gross_energy_spent += 1.0
        if env.last_event == "hazard":
            gross_energy_spent += HAZ_DMG
    rows = _augment_trace(log_path, snapshots)
    death_class = _classify(rows) if env.dead else None
    last_active = next((row for row in reversed(rows)
                        if str(row.get("mode") or row.get("strategy") or "").upper() != "EMERGENCY"), {}) if rows else {}
    discovery_gaps = [b - a for a, b in zip(cache_discovery_steps, cache_discovery_steps[1:])]
    collected_caches = {tuple(row["pos"]) for row in rows
                        if row.get("event") == "collected_cache" and row.get("pos")}
    remaining_known_caches = seen_caches - collected_caches
    death_position = tuple(rows[-1]["forensic_position"]) if rows else env.pos
    nearest_remaining_cache_manhattan = min(
        (abs(c[0] - death_position[0]) + abs(c[1] - death_position[1])
         for c in remaining_known_caches), default=None
    )
    return {
        "seed": seed, "success": env.reached, "dead": env.dead,
        "timeout": not env.reached and not env.dead, "steps": env.step_i,
        "hazard_hits": env.hazard_hits, "remaining_energy": round(env.energy, 3),
        "death_classification": death_class,
        "mode_at_death": (rows[-1].get("mode") or rows[-1].get("strategy")) if rows else None,
        "last_active_mode": (last_active.get("mode") or last_active.get("strategy")),
        "last_active_step": last_active.get("step"),
        "energy_at_last_active_mode": last_active.get("energy"),
        "energy_at_death": rows[-1].get("forensic_energy_before") if rows else None,
        "dist_to_nearest_known_cache": rows[-1].get("safe_dist_to_nearest_cache") if rows else None,
        "dist_to_nearest_visible_cache": min(
            (abs(c[0] - rows[-1]["forensic_position"][0]) + abs(c[1] - rows[-1]["forensic_position"][1])
             for c in rows[-1].get("forensic_visible_caches", [])), default=None
        ) if rows else None,
        "caches_discovered": len(seen_caches),
        "caches_collected": len(collected_caches),
        "uncollected_known_caches_at_end": len(remaining_known_caches),
        "manhattan_dist_to_nearest_uncollected_known_cache_at_death": nearest_remaining_cache_manhattan if env.dead else None,
        "cache_discovery_steps": cache_discovery_steps,
        "cache_discovery_gaps": discovery_gaps,
        "new_cells_revealed": total_new_cells,
        "mean_new_cells_per_step": total_new_cells / max(1, env.step_i),
        "gross_energy_spent": gross_energy_spent,
        "mean_gross_energy_cost_per_step": gross_energy_spent / max(1, env.step_i),
        "steps_since_last_cache_discovery": rows[-1].get("steps_since_last_cache_discovery") if rows else None,
        "ticks_since_last_new_cell_revealed": rows[-1].get("ticks_since_last_new_cell_revealed") if rows else None,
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
    with tempfile.TemporaryDirectory(prefix="sentience-hardest-forensics-") as tmp:
        temp = Path(tmp)
        results = [
            run_seed(seed, args.max_nodes, temp / f"seed-{seed:02d}.jsonl")
            for seed in range(args.seeds)
        ]
        failures = [r for r in results if not r["success"]]
        # Keep detailed traces for failures plus one control; compute calibration
        # statistics over every episode, not only the retained trace subset.
        selected = failures + [r for r in results if r["success"]][:1]
        for result in selected:
            shutil.copy2(temp / result["trace_file"], output / result["trace_file"])
        counts = Counter(r["death_classification"] for r in failures)
        discovery_gaps = [gap for r in results for gap in r["cache_discovery_gaps"]]
        total_steps = sum(r["steps"] for r in results)
        total_new_cells = sum(r["new_cells_revealed"] for r in results)
        total_gross_energy = sum(r["gross_energy_spent"] for r in results)
        death_modes = {}
        for label in sorted({r["death_classification"] or "UNCLASSIFIED" for r in failures}):
            group = [r for r in failures if (r["death_classification"] or "UNCLASSIFIED") == label]
            death_modes[label] = {
                "count": len(group),
                "mean_energy_at_death": round(sum(r["energy_at_death"] or 0 for r in group) / len(group), 3),
            }
        known_distances = [r["dist_to_nearest_known_cache"] for r in failures
                           if r["dist_to_nearest_known_cache"] is not None]
        remaining_cache_distances = [r["manhattan_dist_to_nearest_uncollected_known_cache_at_death"]
                                     for r in failures
                                     if r["manhattan_dist_to_nearest_uncollected_known_cache_at_death"] is not None]
        fewer_than_two_at_death = sum(r["caches_discovered"] < 2 for r in failures)
        mean_gap = (sum(discovery_gaps) / len(discovery_gaps)) if discovery_gaps else None
        mean_energy_cost = total_gross_energy / max(1, total_steps)
        calibration = {
            "episodes": len(results),
            "cache_discovery_gap_count": len(discovery_gaps),
            "mean_steps_between_cache_discoveries": round(mean_gap, 3) if mean_gap is not None else None,
            "mean_cells_revealed_per_step": round(total_new_cells / max(1, total_steps), 3),
            "mean_energy_cost_per_step_gross": round(mean_energy_cost, 4),
            "mean_energy_at_death_by_last_active_mode": death_modes,
            "mean_safe_path_distance_to_nearest_known_cache_at_death": (
                round(sum(known_distances) / len(known_distances), 3) if known_distances else None
            ),
            "deaths_with_safe_path_cache_distance_count": len(known_distances),
            "mean_manhattan_distance_to_nearest_uncollected_known_cache_at_death": (
                round(sum(remaining_cache_distances) / len(remaining_cache_distances), 3)
                if remaining_cache_distances else None
            ),
            "deaths_with_uncollected_known_cache_count": len(remaining_cache_distances),
            "mean_caches_discovered_at_death": round(
                sum(r["caches_discovered"] for r in failures) / max(1, len(failures)), 3
            ),
            "deaths_with_fewer_than_two_caches_pct": round(
                100 * fewer_than_two_at_death / max(1, len(failures)), 2
            ),
            "death_count": len(failures),
            "derivation_notes": [
                "All A/B and cache-count statistics use every episode in this 60-seed trace replay, not only the retained JSONL subset.",
                "Cache discovery means first visibility of a cache tile; gaps are consecutive first-sighting steps within each episode.",
                "Cells revealed counts unique coordinates seen for the first time; it is not the 49-cell theoretical vision window.",
                "Gross energy cost counts 1 per movement and adds hazard damage; cache energy gains are excluded from gross expenditure.",
                "Safe path distance is the controller's logged value; an additional Manhattan distance is computed to any previously seen but uncollected cache, when one remains.",
                "The requested exploration_reserve formula A + margin is dimensionally ambiguous (steps plus energy); no numeric reserve is asserted until units and margin rule are specified.",
                "The requested gamble_burst and cache_selection formulas require a defined frontier path-length metric and expected-return penalty; they are not inferred from these six statistics alone."
            ]
        }
        (output / "phase1-calibration.json").write_text(json.dumps(calibration, indent=2), encoding="utf-8")
        report = {
            "seeds": args.seeds, "max_nodes": args.max_nodes,
            "selection": "all failed episode traces plus first successful control; calibration aggregates all episodes",
            "death_classification_counts": dict(sorted(counts.items())),
            "failures": failures,
            "successful_control": next((r for r in results if r["success"]), None),
            "overall": {
                "success": sum(r["success"] for r in results),
                "deaths": sum(r["dead"] for r in results),
                "timeouts": sum(r["timeout"] for r in results),
                "hazard_hits_mean": round(sum(r["hazard_hits"] for r in results) / max(1, len(results)), 3),
            },
            "calibration": calibration,
            "classification_note": "Heuristic labels from logged decision mode, cache visibility, known-cache distance, and action direction; inspect per-tick traces before treating labels as causal proof.",
        }
        (output / "death-forensics.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

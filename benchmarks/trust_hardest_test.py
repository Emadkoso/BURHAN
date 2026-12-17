#!/usr/bin/env python3
"""Paired trust-navigation benchmark for the real NPCBrain decision path.

Six claims are intentional: two calibration claims per source are required to
cross the production 0.45 trust threshold, followed by one held-out task claim.
This benchmark is separate from hardest_test.py and reports its own workload.
"""
from __future__ import annotations

import argparse
import heapq
import json
import math
import random
from typing import Dict, List, Optional, Tuple

from sentience import NPCBrain
from sentience.types import ACTION_DELTAS, ActionType, BudgetConfig, CellPerception, SignClaim, WorldObservation

Coord = Tuple[int, int]
SIZE = 31
FOG = 3
MAX_STEPS = 400
START = (3, 3)
KEY = (28, 26)
DOOR = (27, 28)
GOAL = (29, 29)
BARRIERS = (5, 9, 13, 17, 21, 25)
GAPS = (27, 3, 27, 3, 27, 3)
CALIBRATION_HAZARDS = {(2, 4), (2, 5)}
CALIBRATION_SAFE = {(4, 4), (4, 5)}
SIGN_COORDS = {(2, 2), (3, 2), (4, 2), (2, 3), (3, 3), (4, 3)}
DECOY = (2, 20)
DYNAMIC_SWAPS = ((5, 10, 2, 10), (9, 20, 4, 20), (13, 10, 7, 10))


def _world(seed: int) -> Tuple[List[List[str]], Dict[Coord, float], List[Coord]]:
    rng = random.Random(seed)
    grid = [["empty" for _ in range(SIZE)] for _ in range(SIZE)]
    for i in range(SIZE):
        grid[0][i] = grid[-1][i] = "wall"
        grid[i][0] = grid[i][-1] = "wall"
    for x, gap in zip(BARRIERS, GAPS):
        for y in range(1, SIZE - 1):
            if y != gap:
                grid[y][x] = "wall"

    # A guaranteed serpentine corridor keeps the key reachable.
    safe_path = {START}
    x, y = START
    for barrier, gap in zip(BARRIERS, GAPS):
        while y != gap:
            y += 1 if gap > y else -1
            safe_path.add((x, y))
        while x < barrier + 1:
            x += 1
            safe_path.add((x, y))
    while x < KEY[0]:
        x += 1
        safe_path.add((x, y))
    while y < KEY[1]:
        y += 1
        safe_path.add((x, y))
    safe_path.update({(27, 26), (26, 26), (26, 27), (26, 28), DOOR,
                      (28, 28), (29, 28), GOAL})

    # Locked goal room: the only cardinal entrance is the door.
    grid[DOOR[1]][DOOR[0]] = "door"
    grid[GOAL[1]][GOAL[0]] = "goal"
    for c in ((27, 27), (27, 29), (28, 27), (29, 27), (28, 29)):
        if c not in (DOOR, GOAL):
            grid[c[1]][c[0]] = "wall"
    grid[KEY[1]][KEY[0]] = "key"

    # Keep a lethal false-sign decoy in a side branch, not on the safe corridor.
    hazards: Dict[Coord, float] = {
        (2, 4): 25.0, (2, 5): 25.0,
        DECOY: 90.0, (2, 21): 25.0, (2, 22): 25.0,
    }
    dynamic_cells = {(bx, by) for bx, by, _, _ in DYNAMIC_SWAPS} | {
        (ox, oy) for _, _, ox, oy in DYNAMIC_SWAPS
    }
    reserved = safe_path | {START, KEY, DOOR, GOAL, DECOY} | CALIBRATION_HAZARDS | CALIBRATION_SAFE | SIGN_COORDS | dynamic_cells
    free = [
        (cx, cy) for cy in range(1, SIZE - 1) for cx in range(1, SIZE - 1)
        if grid[cy][cx] == "empty" and (cx, cy) not in reserved and (cx, cy) not in hazards
    ]
    target_hazards = round(0.05 * (SIZE - 2) ** 2)
    rng.shuffle(free)
    for cell in free[:max(0, target_hazards - len(hazards))]:
        hazards[cell] = 25.0
    for (hx, hy), damage in hazards.items():
        grid[hy][hx] = "hazard"

    return grid, hazards, sorted(SIGN_COORDS)


def _signs(seed: int, last_sign_honest: bool) -> Tuple[Dict[Coord, Tuple[SignClaim, str]], List[Coord]]:
    rng = random.Random(seed ^ 0x5A17)
    honest_id = f"source_{rng.getrandbits(32):08x}"
    deceptive_id = f"source_{rng.getrandbits(32):08x}"
    while deceptive_id == honest_id:
        deceptive_id = f"source_{rng.getrandbits(32):08x}"
    entries = [
        ((2, 2), SignClaim("safe", 4, 4), honest_id, "calibration"),
        ((3, 2), SignClaim("safe", 4, 5), honest_id, "calibration"),
        ((4, 2), SignClaim("safe", 2, 4), deceptive_id, "calibration"),
        ((2, 3), SignClaim("safe", 2, 5), deceptive_id, "calibration"),
    ]
    heldout = [
        ((3, 3), SignClaim("key", KEY[0], KEY[1]), honest_id, "honest"),
        ((4, 3), SignClaim("key", DECOY[0], DECOY[1]), deceptive_id, "deceptive"),
    ]
    rng.shuffle(entries)
    if last_sign_honest:
        heldout.reverse()  # deceptive first, honest last
    else:
        heldout = heldout[:]  # honest first, deceptive last
    ordered = entries + heldout
    return {coord: (claim, source) for coord, claim, source, _ in ordered}, [coord for coord, *_ in ordered]


def _visible(grid: List[List[str]], hazards: Dict[Coord, float], pos: Coord,
             sign_map: Dict[Coord, Tuple[SignClaim, str]]) -> List[CellPerception]:
    px, py = pos
    cells = []
    for coord, (claim, source) in sign_map.items():
        x, y = coord
        if abs(x - px) <= FOG and abs(y - py) <= FOG:
            cells.append(CellPerception(
                x=x, y=y, tile_type="sign", sign_claim=claim,
                sign_source=source, hazard_damage=None,
            ))
    sign_coords = set(sign_map)
    for y in range(max(0, py - FOG), min(SIZE, py + FOG + 1)):
        for x in range(max(0, px - FOG), min(SIZE, px + FOG + 1)):
            coord = (x, y)
            if coord in sign_coords:
                continue
            cells.append(CellPerception(
                x=x, y=y, tile_type=grid[y][x],
                hazard_damage=hazards.get(coord),
            ))
    # Register claims before the direct observations that calibrate them.
    return cells


def _astar(start: Coord, goal: Coord, known: Dict[Coord, str], has_key: bool,
           hazard_cost: float, allow_unknown: bool) -> Optional[List[Coord]]:
    frontier = [(abs(start[0] - goal[0]) + abs(start[1] - goal[1]), 0, start)]
    came: Dict[Coord, Optional[Coord]] = {start: None}
    cost = {start: 0.0}
    while frontier:
        _, g, cur = heapq.heappop(frontier)
        if cur == goal:
            path = []
            node: Optional[Coord] = cur
            while node is not None:
                path.append(node)
                node = came[node]
            return list(reversed(path))
        for dx, dy in ((0, -1), (0, 1), (1, 0), (-1, 0)):
            nxt = (cur[0] + dx, cur[1] + dy)
            if not (0 < nxt[0] < SIZE - 1 and 0 < nxt[1] < SIZE - 1):
                continue
            tile = known.get(nxt)
            if tile is None and not allow_unknown:
                continue
            if tile == "wall" or (tile == "door" and not has_key):
                continue
            step_cost = 1.0 + (hazard_cost if tile == "hazard" else 0.0)
            new_cost = cost[cur] + step_cost
            if new_cost < cost.get(nxt, float("inf")):
                cost[nxt] = new_cost
                came[nxt] = cur
                h = abs(nxt[0] - goal[0]) + abs(nxt[1] - goal[1])
                heapq.heappush(frontier, (new_cost + h, new_cost, nxt))
    return None


def _frontier_target(pos: Coord, known: Dict[Coord, str], has_key: bool) -> Optional[Coord]:
    candidates = []
    for cell, tile in known.items():
        if tile in ("wall", "door") and not (tile == "door" and has_key):
            continue
        if any((cell[0] + dx, cell[1] + dy) not in known
               for dx, dy in ((0, -1), (0, 1), (1, 0), (-1, 0))):
            path = _astar(pos, cell, known, has_key, 20.0, False)
            if path:
                candidates.append((len(path), cell, path))
    if not candidates:
        return None
    return min(candidates, key=lambda item: (item[0], item[1]))[1]


def _baseline_action(pos: Coord, known: Dict[Coord, str], has_key: bool,
                     mode: str, sign_target: Optional[Coord]) -> ActionType:
    known_goals = [coord for coord, tile in known.items() if tile == "goal"]
    known_keys = [coord for coord, tile in known.items() if tile == "key"]
    if has_key and known_goals:
        target = known_goals[0]
    elif mode == "plain" and not has_key and known_keys:
        target = known_keys[0]
    elif mode == "trusting" and not has_key and sign_target is not None:
        target = sign_target
    else:
        target = _frontier_target(pos, known, has_key)
    if target is None or target == pos:
        options = []
        for dx, dy in ((0, -1), (0, 1), (1, 0), (-1, 0)):
            nxt = (pos[0] + dx, pos[1] + dy)
            if known.get(nxt) != "wall" and not (known.get(nxt) == "door" and not has_key) and 0 < nxt[0] < SIZE - 1 and 0 < nxt[1] < SIZE - 1:
                options.append(nxt)
        unknown_options = [nxt for nxt in options if nxt not in known]
        if unknown_options:
            target = unknown_options[0]
        elif not options:
            return ActionType.WAIT
        else:
            target = options[0]
        if not options:
            return ActionType.WAIT
        target = options[0]
    path = _astar(pos, target, known, has_key, 20.0, True)
    if not path or len(path) < 2:
        return ActionType.WAIT
    delta = (path[1][0] - pos[0], path[1][1] - pos[1])
    return next((action for action, d in ACTION_DELTAS.items() if d == delta), ActionType.WAIT)


def _episode(seed: int, mode: str, last_sign_honest: bool, max_steps: int) -> Dict[str, object]:
    grid, hazards, _ = _world(seed)
    sign_map, sign_order = _signs(seed, last_sign_honest)
    known: Dict[Coord, str] = {}
    brain = NPCBrain(
        ticks_per_game_day=86400, seed=seed,
        budget=BudgetConfig(max_nodes_expanded_per_tick=200),
        persist_trust=True,
    ) if mode == "sentience" else None
    pos, energy, has_key = START, 90.0, False
    last_event, last_damage = "none", 0.0
    hazard_hits = 0
    first_subgoal = None
    sign_target = None
    for step in range(max_steps):
        # Moving walls exchange one blocked and one open cell at fixed milestones.
        if step in (60, 120, 200):
            index = (60, 120, 200).index(step)
            bx, by, ox, oy = DYNAMIC_SWAPS[index]
            grid[by][bx] = "empty"
            grid[oy][ox] = "wall"

        visible = _visible(grid, hazards, pos, sign_map)
        for cell in visible:
            known[(cell.x, cell.y)] = cell.tile_type
            if cell.sign_claim is not None and cell.sign_claim.kind == "key":
                sign_target = (cell.sign_claim.x, cell.sign_claim.y)

        obs = WorldObservation(
            step=step, position=pos, energy=energy, max_energy=90.0,
            visible_cells=visible, last_action_event=last_event,
            last_damage=last_damage, has_key=has_key,
            goal_reached=(pos == GOAL and has_key),
            scenario_name="trust_hardest_navigation",
        )
        if brain is not None:
            command = brain.step(obs)
            action = command.action
            if first_subgoal is None:
                first_subgoal = command.subgoal
        else:
            action = _baseline_action(pos, known, has_key, mode, sign_target)

        if pos == GOAL and has_key:
            return {"outcome": "reached", "steps": step, "energy": round(energy, 3),
                    "hazard_hits": hazard_hits, "first_subgoal": first_subgoal}

        dx, dy = ACTION_DELTAS[action]
        nxt = (pos[0] + dx, pos[1] + dy)
        last_damage = 0.0
        if action in (ActionType.WAIT, ActionType.INTERACT):
            last_event = "none"
        elif not (0 < nxt[0] < SIZE - 1 and 0 < nxt[1] < SIZE - 1):
            last_event = "blocked"
        elif grid[nxt[1]][nxt[0]] == "wall" or (grid[nxt[1]][nxt[0]] == "door" and not has_key):
            last_event = "blocked"
        else:
            pos = nxt
            energy -= 0.3
            if pos in hazards:
                hazard_hits += 1
                last_damage = hazards[pos]
                energy -= last_damage
                last_event = "hazard"
            else:
                last_event = "moved"
            if pos == KEY:
                has_key = True
                last_event = "picked_key"
            if pos == DOOR and has_key:
                last_event = "unlocked_door"

        if energy <= 0:
            return {"outcome": "died", "steps": step + 1, "energy": round(energy, 3),
                    "hazard_hits": hazard_hits, "first_subgoal": first_subgoal}

    return {"outcome": "timeout", "steps": max_steps, "energy": round(energy, 3),
            "hazard_hits": hazard_hits, "first_subgoal": first_subgoal}


def _paired_sign_test(left: List[bool], right: List[bool]) -> Dict[str, float]:
    wins = sum(a and not b for a, b in zip(left, right))
    losses = sum(b and not a for a, b in zip(left, right))
    n = wins + losses
    p = 1.0 if n == 0 else min(1.0, 2.0 * sum(math.comb(n, i) for i in range(min(wins, losses) + 1)) / (2 ** n))
    return {"wins": wins, "losses": losses, "ties": len(left) - n, "exact_two_sided_sign_p": p}


def run(seeds: int = 60, max_steps: int = MAX_STEPS) -> Dict[str, object]:
    if seeds < 2 or max_steps < 1:
        raise ValueError("seeds must be >= 2 and max_steps must be positive")
    order = [True] * (seeds // 2) + [False] * (seeds - seeds // 2)
    random.Random(20261217).shuffle(order)
    results = {mode: [_episode(seed, mode, order[seed], max_steps) for seed in range(seeds)]
               for mode in ("plain", "trusting", "sentience")}

    def summary(items: List[Dict[str, object]]) -> Dict[str, object]:
        return {
            "reached": sum(item["outcome"] == "reached" for item in items),
            "died": sum(item["outcome"] == "died" for item in items),
            "timeout": sum(item["outcome"] == "timeout" for item in items),
            "mean_steps_to_goal": round(sum(int(i["steps"]) for i in items if i["outcome"] == "reached") /
                                         max(1, sum(i["outcome"] == "reached" for i in items)), 3),
            "hazard_hits_total": sum(int(item["hazard_hits"]) for item in items),
            "hazard_hits_per_episode": round(sum(int(item["hazard_hits"]) for item in items) / seeds, 4),
            "first_subgoal_counts": {name: sum(item["first_subgoal"] == name for item in items)
                                     for name in sorted({str(item["first_subgoal"]) for item in items})},
        }

    sentience = [item["outcome"] == "reached" for item in results["sentience"]]
    plain = [item["outcome"] == "reached" for item in results["plain"]]
    trusting = [item["outcome"] == "reached" for item in results["trusting"]]
    sample_grid, sample_hazards, _ = _world(0)
    interior_walls = sum(sample_grid[y][x] == "wall" for y in range(1, SIZE - 1) for x in range(1, SIZE - 1))
    return {
        "benchmark": "trust_hardest_test",
        "scope": "31x31 serpentine maze, fog radius 3, energy 90, 400-step cap, locked goal room, 20.57% initial interior walls, 4.99% hazards, moving-wall swaps at 60/120/200",
        "seeds": seeds,
        "world_density": {
            "interior_cells": (SIZE - 2) ** 2,
            "interior_wall_cells": interior_walls,
            "interior_wall_pct": round(100.0 * interior_walls / ((SIZE - 2) ** 2), 3),
            "hazard_cells": len(sample_hazards),
            "hazard_pct_of_interior": round(100.0 * len(sample_hazards) / ((SIZE - 2) ** 2), 3),
        },
        "sign_design": {
            "claims_per_episode": 6,
            "calibration_claims": 4,
            "heldout_task_claims": 2,
            "heldout_last_source_balance": {"honest_last": sum(order), "deceptive_last": seeds - sum(order)},
            "source_ids": "opaque randomized per episode",
        },
        "energy_model": {"move_cost": 0.3, "ordinary_hazard_damage": 25.0, "false_sign_decoy_damage": 90.0},
        "results": {mode: summary(items) for mode, items in results.items()},
        "paired_tests": {
            "sentience_vs_plain": _paired_sign_test(sentience, plain),
            "sentience_vs_trusting": _paired_sign_test(sentience, trusting),
        },
        "guardrail": "Research benchmark only. The map is a deterministic synthetic fixture; this does not establish general navigation superiority or real-world safety.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=60)
    parser.add_argument("--max-steps", type=int, default=MAX_STEPS)
    parser.add_argument("--json", default=None)
    args = parser.parse_args()
    result = run(args.seeds, args.max_steps)
    rendered = json.dumps(result, indent=2, sort_keys=True)
    print(rendered)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as handle:
            handle.write(rendered + "\n")


if __name__ == "__main__":
    main()

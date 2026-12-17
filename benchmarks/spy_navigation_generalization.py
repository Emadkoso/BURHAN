#!/usr/bin/env python3
"""Generalization probes: eight routes with 70%-truthful signs, and an unmarked map."""
from __future__ import annotations

import argparse
import json
import math
import random
from typing import Dict, List, Sequence, Tuple

from sentience import NPCBrain
from benchmarks.baselines.astar_belief_only import AStarBeliefOnlyAgent
from benchmarks.baselines.astar_smart_signs import SmartAStarSignAgent
from sentience.types import ACTION_DELTAS, BudgetConfig, CellPerception, SignClaim, WorldObservation

Coord = Tuple[int, int]
CENTER: Coord = (15, 15)
PATHS: Dict[str, List[Coord]] = {
    "north": [(15, y) for y in range(14, 8, -1)],
    "northeast": [(x, 14) for x in range(15, 21)],
    "east": [(x, 15) for x in range(16, 22)],
    "southeast": [(16, y) for y in range(15, 21)],
    "south": [(15, y) for y in range(16, 22)],
    "southwest": [(x, 16) for x in range(15, 9, -1)],
    "west": [(x, 15) for x in range(14, 8, -1)],
    "northwest": [(14, y) for y in range(15, 9, -1)],
}
ENDPOINTS = {name: path[-1] for name, path in PATHS.items()}
SIGN_SLOTS = {
    "north": (15, 14), "northeast": (16, 14),
    "east": (16, 15), "southeast": (16, 16),
    "south": (15, 16), "southwest": (14, 16),
    "west": (14, 15), "northwest": (14, 14),
}
OPEN = {CENTER}
for path in PATHS.values():
    OPEN.update(path)


def _design(seed: int, with_signs: bool = True) -> Dict[str, object]:
    rng = random.Random(seed)
    sources = [f"src8_{seed}_{i}" for i in range(8)]
    roles = ["honest_90pct"] * 6 + ["deceptive_10pct"] * 2
    rng.shuffle(roles)
    role_by_source = dict(zip(sources, roles))
    true_branch = rng.choice(list(PATHS))
    true_goal = ENDPOINTS[true_branch]
    claims, live = {}, {}
    for source in sources:
        p = 0.90 if role_by_source[source] == "honest_90pct" else 0.10
        supported = rng.random() < p
        live[source] = supported
        claims[source] = true_goal if supported else rng.choice(
            [coord for coord in ENDPOINTS.values() if coord != true_goal]
        )
    slots = list(SIGN_SLOTS.items())
    rng.shuffle(slots)
    rng.shuffle(sources)
    signs = [
        {"slot": slot, "source": source, "claim": claims[source]}
        for (_, slot), source in zip(slots, sources)
    ] if with_signs else []
    signs.sort(key=lambda item: (item["slot"][1], item["slot"][0]))
    return {
        "seed": seed, "true_goal": true_goal, "source_ids": list(role_by_source),
        "source_roles": role_by_source, "live_support": live, "signs": signs,
    }


def _calibrate(brain: NPCBrain, seed: int, design: Dict[str, object]) -> None:
    rng = random.Random(seed ^ 0x8A57C0DE)
    for source in design["source_ids"]:
        p = 0.90 if design["source_roles"][source] == "honest_90pct" else 0.10
        for _ in range(20):
            if rng.random() < p:
                brain.beliefs.evidence.support_source(source, "goal")
            else:
                brain.beliefs.evidence.contradict_source(source, "goal")


def _observation(position: Coord, step: int, last_event: str,
                 design: Dict[str, object]) -> WorldObservation:
    by_slot = {item["slot"]: item for item in design["signs"]}
    visible = []
    px, py = position
    for y in range(py - 2, py + 3):
        for x in range(px - 2, px + 3):
            coord = (x, y)
            sign = by_slot.get(coord)
            if sign:
                visible.append(CellPerception(
                    x=x, y=y, tile_type="sign",
                    sign_claim=SignClaim("goal", sign["claim"][0], sign["claim"][1]),
                    sign_source=sign["source"],
                ))
            else:
                tile = "goal" if coord == design["true_goal"] else (
                    "empty" if coord in OPEN else "wall"
                )
                visible.append(CellPerception(x=x, y=y, tile_type=tile))
    return WorldObservation(
        step=step, position=position, energy=100.0, max_energy=100.0,
        visible_cells=visible, last_action_event=last_event,
        goal_reached=position == design["true_goal"],
        scenario_name="spy_generalization_8_routes",
    )


def _run_agent(seed: int, design: Dict[str, object], kind: str, budget: int) -> Dict[str, object]:
    config = BudgetConfig(
        max_nodes_expanded_per_tick=200, max_belief_updates_per_tick=100,
        max_belief_size=4000, re_plan_interval=1, local_uncertainty_radius=2,
    )
    if kind == "sentience":
        agent = NPCBrain(ticks_per_game_day=86400, seed=seed, budget=config, persist_trust=True)
        if design["signs"]:
            _calibrate(agent, seed, design)
    elif kind == "smart_astar":
        agent = SmartAStarSignAgent(seed=seed, max_nodes=200)
    elif kind == "astar":
        agent = AStarBeliefOnlyAgent(seed=seed, max_nodes=200)
    else:
        raise ValueError(kind)
    position, last_event = CENTER, "none"
    for step in range(budget):
        obs = _observation(position, step, last_event, design)
        command = agent.step(obs)
        dx, dy = ACTION_DELTAS[command.action]
        candidate = (position[0] + dx, position[1] + dy)
        if candidate != position and candidate in OPEN:
            position, last_event = candidate, "moved"
        elif candidate != position:
            last_event = "blocked"
        else:
            last_event = "none"
        if position == design["true_goal"]:
            return {"success": True, "steps": step + 1}
    return {"success": False, "steps": budget}


def _wilson(successes: int, n: int):
    z = 1.959963984540054
    p = successes / float(n)
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [max(0.0, c - m), min(1.0, c + m)]


def _paired(a: Sequence[bool], b: Sequence[bool]):
    wins = sum(x and not y for x, y in zip(a, b))
    losses = sum((not x) and y for x, y in zip(a, b))
    n = wins + losses
    tail = sum(math.comb(n, k) for k in range(min(wins, losses) + 1)) / float(2 ** n) if n else 1.0
    return {"wins": wins, "losses": losses, "ties": len(a) - n,
            "exact_two_sided_p": min(1.0, 2 * tail)}


def _summary(outcomes):
    wins = sum(bool(x["success"]) for x in outcomes)
    return {"successes": wins, "trials": len(outcomes),
            "win_rate": wins / float(len(outcomes)),
            "wilson_95_ci": _wilson(wins, len(outcomes)),
            "mean_steps": sum(x["steps"] for x in outcomes) / float(len(outcomes))}


def run(seeds: int = 100) -> Dict[str, object]:
    if seeds < 20:
        raise ValueError("Use at least 20 seeds.")
    marked, unmarked = [], []
    for seed in range(seeds):
        marked.append(_design(seed, True))
        unmarked.append(_design(seed, False))
    marked_sentience = [_run_agent(i, d, "sentience", 18) for i, d in enumerate(marked)]
    marked_smart = [_run_agent(i, d, "smart_astar", 18) for i, d in enumerate(marked)]
    unmarked_sentience = [_run_agent(i, d, "sentience", 120) for i, d in enumerate(unmarked)]
    unmarked_astar = [_run_agent(i, d, "astar", 120) for i, d in enumerate(unmarked)]
    return {
        "benchmark": "spy_navigation_generalization",
        "seeds": seeds,
        "marked_8_route_70pct_truth": {
            "fixture": "8 distinct cardinal-connected routes; 6/8 sources are 90%-reliable and 2/8 are 10%-reliable; expected aggregate sign truth rate 70%; 18-step budget.",
            "sentience": _summary(marked_sentience),
            "smart_astar": _summary(marked_smart),
            "paired_sentience_vs_smart_astar": _paired(
                [x["success"] for x in marked_sentience],
                [x["success"] for x in marked_smart],
            ),
        },
        "unmarked_8_route": {
            "fixture": "Same 8-route topology with no signs or source history; 120-step budget.",
            "sentience": _summary(unmarked_sentience),
            "astar_belief_only": _summary(unmarked_astar),
            "paired_sentience_vs_astar": _paired(
                [x["success"] for x in unmarked_sentience],
                [x["success"] for x in unmarked_astar],
            ),
        },
        "guardrails": [
            "This is a new synthetic topology, not a real-game or hardware result.",
            "The 70% figure is an expected population prevalence from fixed 90%/10% source classes, not a guarantee for every seed.",
            "No-sign results test exploration parity, not trust calibration.",
            "All agents receive identical per-seed map and step budgets within each scenario.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=100)
    parser.add_argument("--json", default=None)
    args = parser.parse_args()
    result = run(args.seeds)
    rendered = json.dumps(result, indent=2, sort_keys=True)
    print(rendered)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as handle:
            handle.write(rendered + "\n")


if __name__ == "__main__":
    main()

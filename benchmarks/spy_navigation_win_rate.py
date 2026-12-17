#!/usr/bin/env python3
"""End-to-end spy-navigation win-rate benchmark for the production NPCBrain.

This is deliberately separate from spy_benchmark.py: it measures task completion
in a partially observed navigation episode, not only source calibration.
"""
from __future__ import annotations

import argparse
import json
import math
import random
from typing import Dict, List, Optional, Sequence, Tuple

from sentience import NPCBrain
from benchmarks.baselines.astar_belief_only import AStarBeliefOnlyAgent
from benchmarks.baselines.astar_smart_signs import SmartAStarSignAgent
from sentience.types import (
    ACTION_DELTAS,
    ActionType,
    BudgetConfig,
    CellPerception,
    SignClaim,
    WorldObservation,
)

Coord = Tuple[int, int]
CENTER: Coord = (11, 11)
ARM_LENGTH = 9
RADIUS = 3
MAX_STEPS = 24
CALIBRATION_TRIALS = 20
TRUST_THRESHOLD = 0.45

BRANCHES: Dict[str, Coord] = {
    "north": (11, 11 - ARM_LENGTH),
    "east": (11 + ARM_LENGTH, 11),
    "south": (11, 11 + ARM_LENGTH),
    "west": (11 - ARM_LENGTH, 11),
}
SIGN_SLOTS: Dict[str, Coord] = {
    "north": (11, 10),
    "east": (12, 11),
    "south": (11, 12),
    "west": (10, 11),
}


def _cross_cells() -> set[Coord]:
    cells = {CENTER}
    for end in BRANCHES.values():
        x, y = CENTER
        dx = 0 if end[0] == x else (1 if end[0] > x else -1)
        dy = 0 if end[1] == y else (1 if end[1] > y else -1)
        while (x, y) != end:
            x += dx
            y += dy
            cells.add((x, y))
    return cells


OPEN_CELLS = _cross_cells()


def _episode_design(seed: int) -> Dict[str, object]:
    """Create opaque source roles, calibrated histories, and one live claim/source."""
    rng = random.Random(seed)
    source_ids = [f"src_{rng.getrandbits(32):08x}" for _ in range(4)]
    while len(set(source_ids)) != 4:
        source_ids = [f"src_{rng.getrandbits(32):08x}" for _ in range(4)]

    roles = ["honest_70pct", "deceptive_20pct", "drifting_90_to_10pct", "new_source"]
    rng.shuffle(roles)
    role_by_source = dict(zip(source_ids, roles))
    true_branch = rng.choice(list(BRANCHES))
    true_goal = BRANCHES[true_branch]

    claims: Dict[str, Coord] = {}
    live_support: Dict[str, bool] = {}
    for source in source_ids:
        role = role_by_source[source]
        probability = {
            "honest_70pct": 0.70,
            "deceptive_20pct": 0.20,
            "drifting_90_to_10pct": 0.10,
            "new_source": 0.35,
        }[role]
        supported = rng.random() < probability
        live_support[source] = supported
        if supported:
            claims[source] = true_goal
        else:
            decoys = [coord for coord in BRANCHES.values() if coord != true_goal]
            claims[source] = rng.choice(decoys)

    # Randomize which source appears in each visible sign slot. The NPC's
    # insertion order is therefore not correlated with source quality.
    slots = list(SIGN_SLOTS.items())
    rng.shuffle(slots)
    sources_in_observation_order = list(source_ids)
    rng.shuffle(sources_in_observation_order)
    signs = []
    for (branch_name, slot), source in zip(slots, sources_in_observation_order):
        signs.append({
            "slot": slot,
            "slot_branch": branch_name,
            "source": source,
            "claim": claims[source],
        })
    signs.sort(key=lambda item: (item["slot"][1], item["slot"][0]))

    return {
        "true_goal": true_goal,
        "true_branch": true_branch,
        "source_roles": role_by_source,
        "source_ids": source_ids,
        "claims": claims,
        "live_support": live_support,
        "signs": signs,
    }


def _calibrate(brain: NPCBrain, seed: int, design: Dict[str, object]) -> None:
    """Feed verified historical outcomes through the production EvidenceTracker."""
    rng = random.Random(seed ^ 0x5A17C0DE)
    tracker = brain.beliefs.evidence
    roles = design["source_roles"]
    for source in design["source_ids"]:
        role = roles[source]
        if role == "new_source":
            continue
        if role == "honest_70pct":
            probabilities = [0.70] * CALIBRATION_TRIALS
        elif role == "deceptive_20pct":
            probabilities = [0.20] * CALIBRATION_TRIALS
        else:
            probabilities = [0.90] * CALIBRATION_TRIALS + [0.10] * CALIBRATION_TRIALS
        for probability in probabilities:
            if rng.random() < probability:
                tracker.support_source(source, "goal")
            else:
                tracker.contradict_source(source, "goal")


def _tile_at(coord: Coord, design: Dict[str, object]) -> str:
    if coord == design["true_goal"]:
        return "goal"
    if coord in OPEN_CELLS:
        return "empty"
    return "wall"


def _observation(
    position: Coord,
    step: int,
    last_event: str,
    design: Dict[str, object],
) -> WorldObservation:
    sign_by_slot = {item["slot"]: item for item in design["signs"]}
    px, py = position
    visible: List[CellPerception] = []
    for y in range(py - RADIUS, py + RADIUS + 1):
        for x in range(px - RADIUS, px + RADIUS + 1):
            coord = (x, y)
            sign = sign_by_slot.get(coord)
            if sign is not None:
                visible.append(CellPerception(
                    x=x,
                    y=y,
                    tile_type="sign",
                    sign_claim=SignClaim("goal", sign["claim"][0], sign["claim"][1]),
                    sign_source=sign["source"],
                ))
            else:
                visible.append(CellPerception(
                    x=x,
                    y=y,
                    tile_type=_tile_at(coord, design),
                ))
    return WorldObservation(
        step=step,
        position=position,
        energy=100.0,
        max_energy=100.0,
        visible_cells=visible,
        last_action_event=last_event,
        goal_reached=position == design["true_goal"],
        scenario_name="spy_navigation_win_rate",
    )


def _run_sentience(seed: int, design: Dict[str, object]) -> Dict[str, object]:
    brain = NPCBrain(
        ticks_per_game_day=86400,
        seed=seed,
        budget=BudgetConfig(
            max_nodes_expanded_per_tick=200,
            max_belief_updates_per_tick=100,
            max_belief_size=2000,
            re_plan_interval=1,
            local_uncertainty_radius=3,
        ),
        persist_trust=True,
    )
    _calibrate(brain, seed, design)
    position = CENTER
    last_event = "none"
    first_subgoal: Optional[str] = None

    for step in range(MAX_STEPS):
        command = brain.step(_observation(position, step, last_event, design))
        if first_subgoal is None:
            first_subgoal = command.subgoal
        dx, dy = ACTION_DELTAS[command.action]
        candidate = (position[0] + dx, position[1] + dy)
        if candidate != position and candidate in OPEN_CELLS:
            position = candidate
            last_event = "moved"
        elif candidate != position:
            last_event = "blocked"
        else:
            last_event = "none"
        if position == design["true_goal"]:
            return {
                "success": True,
                "steps": step + 1,
                "first_subgoal": first_subgoal,
                "final_position": position,
            }

    return {
        "success": False,
        "steps": MAX_STEPS,
        "first_subgoal": first_subgoal,
        "final_position": position,
    }


def _run_single_route(target: Coord, design: Dict[str, object]) -> Dict[str, object]:
    """Execute the shortest cardinal route to one claim without trust calibration."""
    position = CENTER
    route_length = abs(target[0] - CENTER[0]) + abs(target[1] - CENTER[1])
    if route_length > MAX_STEPS:
        return {"success": False, "steps": MAX_STEPS}
    # The cross has exactly one shortest route from the center to each endpoint.
    for step in range(1, route_length + 1):
        if target[0] != CENTER[0]:
            position = (position[0] + (1 if target[0] > CENTER[0] else -1), position[1])
        else:
            position = (position[0], position[1] + (1 if target[1] > CENTER[1] else -1))
        if position == design["true_goal"]:
            return {"success": True, "steps": step}
    return {"success": False, "steps": route_length}



def _run_astar_belief_only(seed: int, design: Dict[str, object]) -> Dict[str, object]:
    """Run repository A* + belief-only baseline on identical observations."""
    agent = AStarBeliefOnlyAgent(seed=seed, max_nodes=200)
    position = CENTER
    last_event = "none"
    for step in range(MAX_STEPS):
        command = agent.step(_observation(position, step, last_event, design))
        dx, dy = ACTION_DELTAS[command.action]
        candidate = (position[0] + dx, position[1] + dy)
        if candidate != position and candidate in OPEN_CELLS:
            position, last_event = candidate, "moved"
        elif candidate != position:
            last_event = "blocked"
        else:
            last_event = "none"
        if position == design["true_goal"]:
            return {"success": True, "steps": step + 1,
                    "nodes_expanded": agent.nodes_expanded_total}
    return {"success": False, "steps": MAX_STEPS,
            "nodes_expanded": agent.nodes_expanded_total}


def _run_smart_astar(seed: int, design: Dict[str, object]) -> Dict[str, object]:
    """Run observation-driven A*: try first unrefuted sign, reject only on direct evidence."""
    agent = SmartAStarSignAgent(seed=seed, max_nodes=200)
    position = CENTER
    last_event = "none"
    for step in range(MAX_STEPS):
        command = agent.step(_observation(position, step, last_event, design))
        dx, dy = ACTION_DELTAS[command.action]
        candidate = (position[0] + dx, position[1] + dy)
        if candidate != position and candidate in OPEN_CELLS:
            position, last_event = candidate, "moved"
        elif candidate != position:
            last_event = "blocked"
        else:
            last_event = "none"
        if position == design["true_goal"]:
            return {"success": True, "steps": step + 1,
                    "nodes_expanded": agent.nodes_expanded_total,
                    "rejected_sources": sorted(agent.rejected_sources)}
    return {"success": False, "steps": MAX_STEPS,
            "nodes_expanded": agent.nodes_expanded_total,
            "rejected_sources": sorted(agent.rejected_sources)}


def _wilson(successes: int, trials: int) -> Tuple[float, float]:
    if trials <= 0:
        return 0.0, 0.0
    z = 1.959963984540054
    p = successes / float(trials)
    denominator = 1.0 + z * z / trials
    center = (p + z * z / (2.0 * trials)) / denominator
    margin = z * math.sqrt((p * (1.0 - p) / trials) + z * z / (4.0 * trials * trials)) / denominator
    return max(0.0, center - margin), min(1.0, center + margin)


def _paired_sign_test(candidate: Sequence[bool], baseline: Sequence[bool]) -> Dict[str, object]:
    wins = sum(a and not b for a, b in zip(candidate, baseline))
    losses = sum((not a) and b for a, b in zip(candidate, baseline))
    n = wins + losses
    if n == 0:
        p_value = 1.0
    else:
        tail = sum(math.comb(n, k) for k in range(min(wins, losses) + 1)) / float(2 ** n)
        p_value = min(1.0, 2.0 * tail)
    return {
        "candidate_wins": wins,
        "candidate_losses": losses,
        "ties": len(candidate) - n,
        "discordant_pairs": n,
        "two_sided_exact_p": p_value,
    }


def run(seeds: int = 100) -> Dict[str, object]:
    if seeds < 20:
        raise ValueError("Use at least 20 seeds for this navigation diagnostic.")

    records = []
    for seed in range(seeds):
        design = _episode_design(seed)
        sentience = _run_sentience(seed, design)

        # Baseline 1: choose a branch without using source reliability.
        blind_rng = random.Random(seed ^ 0xB11D)
        blind_branch = blind_rng.choice(list(BRANCHES))
        blind = _run_single_route(BRANCHES[blind_branch], design)

        # Baseline 2: follow the final sign in the same randomized visible order.
        latest_sign = design["signs"][-1]
        latest = _run_single_route(latest_sign["claim"], design)
        astar = _run_astar_belief_only(seed, design)
        smart_astar = _run_smart_astar(seed, design)

        records.append({
            "seed": seed,
            "sentience": bool(sentience["success"]),
            "blind_route": bool(blind["success"]),
            "latest_sign": bool(latest["success"]),
            "astar_belief_only": bool(astar["success"]),
            "smart_astar_sign_search": bool(smart_astar["success"]),
            "smart_astar_steps": smart_astar["steps"],
            "smart_astar_nodes_expanded": smart_astar["nodes_expanded"],
            "smart_astar_rejected_sources": smart_astar["rejected_sources"],
            "astar_belief_only_steps": astar["steps"],
            "astar_nodes_expanded": astar["nodes_expanded"],
            "sentience_steps": sentience["steps"],
            "sentience_first_subgoal": sentience["first_subgoal"],
            "blind_steps": blind["steps"],
            "latest_sign_steps": latest["steps"],
            "source_roles": design["source_roles"],
            "live_claim_support": design["live_support"],
            "selected_sign_order": [
                {"source": item["source"], "claim": item["claim"]}
                for item in design["signs"]
            ],
        })

    sentience_outcomes = [r["sentience"] for r in records]
    blind_outcomes = [r["blind_route"] for r in records]
    latest_outcomes = [r["latest_sign"] for r in records]
    astar_outcomes = [r["astar_belief_only"] for r in records]
    smart_astar_outcomes = [r["smart_astar_sign_search"] for r in records]
    wins = sum(sentience_outcomes)
    low, high = _wilson(wins, seeds)

    return {
        "benchmark": "spy_navigation_win_rate",
        "version": 1,
        "seeds": seeds,
        "task": {
            "environment": "partially observed four-arm corridor with one hidden goal",
            "candidate_branches": 4,
            "corridor_length": ARM_LENGTH,
            "observation_radius": RADIUS,
            "step_budget": MAX_STEPS,
            "sources_per_episode": 4,
            "source_profiles": {
                "honest_70pct": "20 verified historical claims at 70% support probability",
                "deceptive_20pct": "20 verified historical claims at 20% support probability",
                "drifting_90_to_10pct": "20 claims at 90%, then 20 at 10%",
                "new_source": "unseen source; production default trust applies",
            },
            "live_claim_profiles": {
                "honest_70pct": 0.70,
                "deceptive_20pct": 0.20,
                "drifting_90_to_10pct": 0.10,
                "new_source": 0.35,
            },
            "randomization": "source IDs, source roles, true branch, live outcomes, decoy targets, and sign-slot assignment are seeded",
        },
        "results": {
            "sentience": {
                "successes": wins,
                "trials": seeds,
                "win_rate": wins / float(seeds),
                "wilson_95_ci": [low, high],
            },
            "blind_route_baseline": {
                "successes": sum(blind_outcomes),
                "trials": seeds,
                "win_rate": sum(blind_outcomes) / float(seeds),
                "wilson_95_ci": list(_wilson(sum(blind_outcomes), seeds)),
            },
            "latest_sign_baseline": {
                "successes": sum(latest_outcomes),
                "trials": seeds,
                "win_rate": sum(latest_outcomes) / float(seeds),
                "wilson_95_ci": list(_wilson(sum(latest_outcomes), seeds)),
            },
            "smart_astar_sign_search_baseline": {
                "successes": sum(smart_astar_outcomes),
                "trials": seeds,
                "win_rate": sum(smart_astar_outcomes) / float(seeds),
                "wilson_95_ci": list(_wilson(sum(smart_astar_outcomes), seeds)),
                "description": "Production A* + belief map + Navigator; selects first unrefuted sign and rejects it only after direct observation contradicts the target; no source history or trust calibration.",
            },
            "astar_belief_only_baseline": {
                "successes": sum(astar_outcomes),
                "trials": seeds,
                "win_rate": sum(astar_outcomes) / float(seeds),
                "wilson_95_ci": list(_wilson(sum(astar_outcomes), seeds)),
                "description": "A* + production belief map + Navigator; no source-trust calibration or deception detection.",
            },
        },
        "paired_comparisons": {
            "sentience_vs_blind_route": _paired_sign_test(sentience_outcomes, blind_outcomes),
            "sentience_vs_latest_sign": _paired_sign_test(sentience_outcomes, latest_outcomes),
            "sentience_vs_astar_belief_only": _paired_sign_test(sentience_outcomes, astar_outcomes),
            "sentience_vs_smart_astar_sign_search": _paired_sign_test(sentience_outcomes, smart_astar_outcomes),
        },
        "acceptance_targets": {
            "sentience_win_rate_at_least_0_70": wins / float(seeds) >= 0.70,
            "exact_p_below_0_05_vs_both_baselines": (
                _paired_sign_test(sentience_outcomes, blind_outcomes)["two_sided_exact_p"] < 0.05
                and _paired_sign_test(sentience_outcomes, latest_outcomes)["two_sided_exact_p"] < 0.05
                and _paired_sign_test(sentience_outcomes, astar_outcomes)["two_sided_exact_p"] < 0.05
                and _paired_sign_test(sentience_outcomes, smart_astar_outcomes)["two_sided_exact_p"] < 0.05
            ),
            "note": "Targets are reported, never used to alter seeds, scoring, or fixture generation.",
        },
        "guardrails": [
            "NPCBrain is the production implementation under test; source calibration uses its production EvidenceTracker.",
            "Both baselines use the same seeded episode and the same 24-step task budget.",
            "This is a controlled synthetic navigation diagnostic, not a commercial benchmark or proof of general navigation superiority.",
            "The blind-route baseline is a randomized uninformed branch choice, not a claim about a specific A* implementation.",
            "The latest-sign baseline follows the final visible claim without source calibration.",
            "A* belief-only baseline uses the same observations, production belief map, and Navigator, but omits source-trust calibration and deception detection.",
            "Smart A* uses the production belief map and Navigator, tries the first unrefuted sign, and rejects it only after direct observation contradicts the target; it receives no source reliability history.",
            "The oracle A* baseline has hidden-map access and is not a fair partially observed comparator.",
            "A passing result applies only to this fixture, source profiles, and recorded implementation revision.",
        ],
        "episodes": records,
    }


def main() -> None:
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

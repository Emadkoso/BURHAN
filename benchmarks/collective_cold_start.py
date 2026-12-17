#!/usr/bin/env python3
"""Paired 20-agent cold-start evaluation for the optional KnowledgeCommons lookup."""
from __future__ import annotations

import argparse
import json
import random
from typing import Dict, List, Tuple

from sentience import NPCBrain
from sentience.collective import KnowledgeCommons
from sentience.types import (
    ACTION_DELTAS, BudgetConfig, CellPerception, SignClaim, WorldObservation,
)

CENTER: Tuple[int, int] = (11, 11)
ARM_LENGTH = 9
RADIUS = 3
STEP_BUDGET = 100
BRANCHES = {
    "north": (11, 2), "east": (20, 11),
    "south": (11, 20), "west": (2, 11),
}
SIGN_SLOTS = {
    "north": (11, 10), "east": (12, 11),
    "south": (11, 12), "west": (10, 11),
}


def open_cells():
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


OPEN = open_cells()


def episode(seed: int) -> Dict[str, object]:
    rng = random.Random(seed)
    source_ids = [f"cold_{seed}_{i}" for i in range(4)]
    roles = ["honest_70pct", "deceptive_20pct", "drifting_90_to_10pct", "new_source"]
    rng.shuffle(roles)
    role_by_source = dict(zip(source_ids, roles))
    true_branch = rng.choice(list(BRANCHES))
    true_goal = BRANCHES[true_branch]
    claims, live = {}, {}
    for source in source_ids:
        probability = {
            "honest_70pct": 0.70, "deceptive_20pct": 0.20,
            "drifting_90_to_10pct": 0.10, "new_source": 0.35,
        }[role_by_source[source]]
        supported = rng.random() < probability
        live[source] = supported
        claims[source] = true_goal if supported else rng.choice(
            [coord for coord in BRANCHES.values() if coord != true_goal]
        )
    slots = list(SIGN_SLOTS.items())
    rng.shuffle(slots)
    sources = list(source_ids)
    rng.shuffle(sources)
    signs = []
    for (branch, slot), source in zip(slots, sources):
        signs.append({"slot": slot, "source": source, "claim": claims[source]})
    signs.sort(key=lambda item: (item["slot"][1], item["slot"][0]))
    return {
        "seed": seed, "true_goal": true_goal, "source_ids": source_ids,
        "source_roles": role_by_source, "live_support": live, "signs": signs,
    }


def build_shared_commons(episodes: List[Dict[str, object]]) -> KnowledgeCommons:
    commons = KnowledgeCommons()
    for design in episodes:
        seed = int(design["seed"])
        rng = random.Random(seed ^ 0x5A17C0DE)
        roles = design["source_roles"]
        for source in design["source_ids"]:
            role = roles[source]
            if role == "new_source":
                continue
            if role == "honest_70pct":
                probabilities = [0.70] * 20
            elif role == "deceptive_20pct":
                probabilities = [0.20] * 20
            else:
                probabilities = [0.90] * 20 + [0.10] * 20
            for index, probability in enumerate(probabilities):
                outcome = "supports" if rng.random() < probability else "contradicts"
                claim_id = f"history-{source}-{index}"
                commons.add_claim(claim_id, "historical goal sign outcome", "goal")
                commons.add_evidence(
                    f"evidence-{source}-{index}", claim_id,
                    reporter_id=f"prior-agent-{index}", source_id=source,
                    observation_id=f"historical-frame-{source}-{index}",
                    outcome=outcome,
                )
    return commons


def observation(position, step, last_event, design):
    sign_by_slot = {item["slot"]: item for item in design["signs"]}
    visible = []
    px, py = position
    for y in range(py - RADIUS, py + RADIUS + 1):
        for x in range(px - RADIUS, px + RADIUS + 1):
            coord = (x, y)
            sign = sign_by_slot.get(coord)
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
        scenario_name="collective_cold_start",
    )


def run_agent(seed: int, design: Dict[str, object], commons=None) -> Dict[str, object]:
    brain = NPCBrain(
        ticks_per_game_day=86400, seed=seed,
        budget=BudgetConfig(
            max_nodes_expanded_per_tick=200, max_belief_updates_per_tick=100,
            max_belief_size=2000, re_plan_interval=1, local_uncertainty_radius=3,
        ),
        persist_trust=True, knowledge_commons=commons,
    )
    position, last_event = CENTER, "none"
    wrong_shared_selections = 0
    shared_selections = 0
    last_selected_target = None
    for step in range(STEP_BUDGET):
        command = brain.step(observation(position, step, last_event, design))
        if command.subgoal.startswith("trusted_claim_"):
            selected = brain.navigator.cached_goal
            if selected is not None and selected != last_selected_target:
                shared_selections += 1
                if selected != design["true_goal"]:
                    wrong_shared_selections += 1
                last_selected_target = selected
        else:
            last_selected_target = None
        dx, dy = ACTION_DELTAS[command.action]
        candidate = (position[0] + dx, position[1] + dy)
        if candidate != position and candidate in OPEN:
            position, last_event = candidate, "moved"
        elif candidate != position:
            last_event = "blocked"
        else:
            last_event = "none"
        if position == design["true_goal"]:
            return {
                "success": True, "steps": step + 1,
                "wrong_shared_selections": wrong_shared_selections,
                "shared_selections": shared_selections,
            }
    return {
        "success": False, "steps": STEP_BUDGET,
        "wrong_shared_selections": wrong_shared_selections,
        "shared_selections": shared_selections,
    }


def run(agents: int = 20) -> Dict[str, object]:
    if agents < 20:
        raise ValueError("Cold-start acceptance requires at least 20 paired fresh agents.")
    designs = [episode(seed) for seed in range(agents)]
    commons = build_shared_commons(designs)
    control = [run_agent(int(d["seed"]), d) for d in designs]
    treatment = [run_agent(int(d["seed"]), d, commons) for d in designs]
    control_steps = sum(x["steps"] for x in control) / float(len(control))
    treatment_steps = sum(x["steps"] for x in treatment) / float(len(treatment))
    control_success = sum(bool(x["success"]) for x in control)
    treatment_success = sum(bool(x["success"]) for x in treatment)
    treatment_selected = sum(x["shared_selections"] for x in treatment)
    treatment_wrong = sum(x["wrong_shared_selections"] for x in treatment)
    control_selected = sum(x["shared_selections"] for x in control)
    control_wrong = sum(x["wrong_shared_selections"] for x in control)
    control_error = control_wrong / float(control_selected) if control_selected else None
    treatment_error = treatment_wrong / float(treatment_selected) if treatment_selected else 0.0
    savings = (control_steps - treatment_steps) / control_steps if control_steps else 0.0
    return {
        "benchmark": "collective_cold_start",
        "agents_per_group": agents,
        "paired_seeds": list(range(agents)),
        "control_from_scratch": {
            "successes": control_success, "agents": agents,
            "completion_rate": control_success / float(agents),
            "mean_steps_to_goal": control_steps,
            "wrong_claim_selections": control_wrong,
            "claim_selections": control_selected,
            "propagated_error_rate": control_error,
            "propagated_error_rate_comparable": control_error is not None,
        },
        "commons_treatment": {
            "successes": treatment_success, "agents": agents,
            "completion_rate": treatment_success / float(agents),
            "mean_steps_to_goal": treatment_steps,
            "wrong_claim_selections": treatment_wrong,
            "claim_selections": treatment_selected,
            "propagated_error_rate": treatment_error,
            "propagated_error_rate_comparable": True,
        },
        "relative_step_savings": savings,
        "acceptance_targets": {
            "at_least_40_percent_fewer_steps": savings >= 0.40,
            "no_higher_propagated_error_rate": (
                control_error is not None and treatment_error <= control_error
            ),
            "no_lower_completion_rate": treatment_success >= control_success,
        },
        "limitations": [
            "20 paired synthetic four-arm episodes; exploratory pilot, not a generalization claim.",
            "The shared Commons contains historical source outcomes only; each treatment NPCBrain starts with empty local source history.",
            "The score is a Beta(1,1)-smoothed empirical support fraction, not a probability of truth.",
            "The control makes no sign-based claim selections, so its claim-propagation error rate is undefined rather than zero; the no-higher-error target is therefore not comparable in this pilot.",
            "The benchmark tests the optional NPCBrain Commons lookup path, not multi-process distributed synchronization.",
        ],
        "episodes": [
            {"seed": i, "control": control[i], "treatment": treatment[i]}
            for i in range(agents)
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agents", type=int, default=20)
    parser.add_argument("--json", default=None)
    args = parser.parse_args()
    result = run(args.agents)
    rendered = json.dumps(result, indent=2, sort_keys=True)
    print(rendered)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as handle:
            handle.write(rendered + "\n")


if __name__ == "__main__":
    main()

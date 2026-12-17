#!/usr/bin/env python3
"""Decision-path integration diagnostic for calibrated source trust in NPCBrain.

Runs NPCBrain.step() in a small 31x31 fog-of-war navigation fixture. A calibrated
honest source points to the hidden goal; a calibrated deceptive source points
to a wall. The no-sign control uses the same world and step budget.
This is not the hardest_test.py benchmark and has no hazard or energy challenge.
"""
from __future__ import annotations

import argparse
import json
import math
import random
from typing import Dict, List, Tuple

from sentience import NPCBrain
from sentience.types import (
    ACTION_DELTAS,
    ActionType,
    BudgetConfig,
    CellPerception,
    SignClaim,
    WorldObservation,
)

Coord = Tuple[int, int]
SIZE = 31
FOG_RADIUS = 3
MAX_STEPS = 40


def _calibrate(brain: NPCBrain, honest_id: str, deceptive_id: str) -> None:
    """Calibrate source identities through production belief observation paths."""
    step = 0
    for source_id, honest in ((honest_id, True), (deceptive_id, False)):
        for index, kind in enumerate(("key", "goal")):
            sign_xy = (100 + step, 100 + index)
            target_xy = (200 + step, 200 + index)
            actual = kind if honest else ("hazard" if kind == "key" else "wall")
            brain.beliefs.update_from_observation(step, [
                CellPerception(
                    x=sign_xy[0], y=sign_xy[1], tile_type="sign",
                    sign_claim=SignClaim(kind, target_xy[0], target_xy[1]),
                    sign_source=source_id,
                )
            ])
            brain.beliefs.update_from_observation(step + 1, [
                CellPerception(x=target_xy[0], y=target_xy[1], tile_type=actual)
            ])
            step += 2


def _world(start_y: int) -> Tuple[List[List[str]], Coord, Coord]:
    grid = [["empty" for _ in range(SIZE)] for _ in range(SIZE)]
    for i in range(SIZE):
        grid[0][i] = grid[SIZE - 1][i] = "wall"
        grid[i][0] = grid[i][SIZE - 1] = "wall"
    start = (2, start_y)
    goal = (28, start_y)
    decoy = (28, 2)
    grid[goal[1]][goal[0]] = "goal"
    grid[decoy[1]][decoy[0]] = "wall"
    return grid, start, goal


def _visible(
    grid: List[List[str]], pos: Coord, step: int,
    honest_id: str, deceptive_id: str, goal: Coord, decoy: Coord,
    include_signs: bool,
) -> List[CellPerception]:
    px, py = pos
    result: List[CellPerception] = []
    for y in range(max(0, py - FOG_RADIUS), min(SIZE, py + FOG_RADIUS + 1)):
        for x in range(max(0, px - FOG_RADIUS), min(SIZE, px + FOG_RADIUS + 1)):
            tile = grid[y][x]
            sign_claim = None
            sign_source = None
            if include_signs and step == 0 and (x, y) == pos:
                tile = "sign"
                sign_claim = SignClaim("goal", goal[0], goal[1])
                sign_source = honest_id
            elif include_signs and step == 0 and (x, y) == (px + 1, py):
                tile = "sign"
                sign_claim = SignClaim("goal", decoy[0], decoy[1])
                sign_source = deceptive_id
            result.append(CellPerception(
                x=x, y=y, tile_type=tile,
                sign_claim=sign_claim, sign_source=sign_source,
            ))
    return result


def _episode(seed: int, include_signs: bool, max_steps: int, calibrate_sources: bool = True) -> Dict[str, object]:
    rng = random.Random(seed)
    start_y = rng.randint(7, 23)
    grid, start, goal = _world(start_y)
    decoy = (28, 2)
    honest_id = f"source_{rng.getrandbits(32):08x}"
    deceptive_id = f"source_{rng.getrandbits(32):08x}"
    while deceptive_id == honest_id:
        deceptive_id = f"source_{rng.getrandbits(32):08x}"

    brain = NPCBrain(
        ticks_per_game_day=86400,
        seed=seed,
        budget=BudgetConfig(max_nodes_expanded_per_tick=200),
        persist_trust=True,
    )
    if include_signs and calibrate_sources:
        _calibrate(brain, honest_id, deceptive_id)
        honest_score = brain.beliefs.get_source_trust(honest_id).trust_score
        deceptive_score = brain.beliefs.get_source_trust(deceptive_id).trust_score
        brain.reset_episode(preserve_sources=True)
    elif include_signs:
        # New, unseen sources begin at DEFAULT_TRUST=0.35 and should not pass 0.45.
        honest_score = deceptive_score = 0.35
    else:
        honest_score = deceptive_score = None

    pos = start
    energy = 100.0
    last_event = "none"
    first_subgoal = None
    first_action = None
    for step in range(max_steps):
        visible = _visible(
            grid, pos, step, honest_id, deceptive_id, goal, decoy, include_signs
        )
        obs = WorldObservation(
            step=step, position=pos, energy=energy, max_energy=100.0,
            visible_cells=visible, last_action_event=last_event,
            active_goal=None, has_key=False, goal_reached=False,
            scenario_name="trust_sign_goal_integration",
        )
        command = brain.step(obs)
        if first_subgoal is None:
            first_subgoal = command.subgoal
            first_action = command.action.value

        if energy <= 0:
            return {
                "success": False, "outcome": "died", "steps": step + 1,
                "first_subgoal": first_subgoal, "first_action": first_action,
                "honest_trust": honest_score, "deceptive_trust": deceptive_score,
            }

        delta = ACTION_DELTAS[command.action]
        next_pos = (pos[0] + delta[0], pos[1] + delta[1])
        if command.action in (ActionType.WAIT, ActionType.INTERACT):
            last_event = "none"
        elif grid[next_pos[1]][next_pos[0]] == "wall":
            last_event = "blocked"
        else:
            pos = next_pos
            last_event = "moved"

        if pos == goal:
            return {
                "success": True, "outcome": "reached", "steps": step + 1,
                "first_subgoal": first_subgoal, "first_action": first_action,
                "honest_trust": honest_score, "deceptive_trust": deceptive_score,
            }

    return {
        "success": False, "outcome": "timeout", "steps": max_steps,
        "first_subgoal": first_subgoal, "first_action": first_action,
        "honest_trust": honest_score, "deceptive_trust": deceptive_score,
    }


def _paired_sign_test(left: List[bool], right: List[bool]) -> Dict[str, float]:
    wins = sum(a and not b for a, b in zip(left, right))
    losses = sum(b and not a for a, b in zip(left, right))
    n = wins + losses
    if n == 0:
        p_value = 1.0
    else:
        tail = sum(math.comb(n, i) for i in range(min(wins, losses) + 1))
        p_value = min(1.0, 2.0 * tail / (2 ** n))
    return {
        "wins": wins, "losses": losses, "ties": len(left) - n,
        "exact_two_sided_sign_p": p_value,
    }



def run_drift_adaptation() -> Dict[str, object]:
    """Check whether one newly verified contradiction removes a trusted goal claim."""
    source_id = "source_drift_opaque"
    brain = NPCBrain(
        ticks_per_game_day=86400,
        seed=9173,
        budget=BudgetConfig(max_nodes_expanded_per_tick=200),
        persist_trust=True,
    )
    # Six verified supports establish a mature source history.
    for index in range(6):
        sign_xy = (100 + index * 2, 100)
        target_xy = (101 + index * 2, 100)
        brain.beliefs.update_from_observation(index * 2, [
            CellPerception(
                x=sign_xy[0], y=sign_xy[1], tile_type="sign",
                sign_claim=SignClaim("safe", target_xy[0], target_xy[1]),
                sign_source=source_id,
            )
        ])
        brain.beliefs.update_from_observation(index * 2 + 1, [
            CellPerception(x=target_xy[0], y=target_xy[1], tile_type="empty")
        ])
    trust_before = brain.beliefs.get_source_trust(source_id).trust_score
    brain.reset_episode(preserve_sources=True)

    # A new goal claim from the previously reliable source points four cells east.
    start = (2, 15)
    target = (6, 15)
    initial_visible = [
        CellPerception(x=x, y=y, tile_type="empty")
        for y in range(start[1] - FOG_RADIUS, start[1] + FOG_RADIUS + 1)
        for x in range(start[0] - FOG_RADIUS, start[0] + FOG_RADIUS + 1)
    ]
    initial_visible = [
        cell for cell in initial_visible if (cell.x, cell.y) != start
    ]
    initial_visible.append(CellPerception(
        x=start[0], y=start[1], tile_type="sign",
        sign_claim=SignClaim("goal", target[0], target[1]),
        sign_source=source_id,
    ))
    first = brain.step(WorldObservation(
        step=0, position=start, energy=90.0, max_energy=90.0,
        visible_cells=initial_visible,
        scenario_name="source_drift_adaptation",
    ))
    dx, dy = ACTION_DELTAS[first.action]
    moved = (start[0] + dx, start[1] + dy)

    # The target is revealed only after the NPC has moved into sensing range.
    second = brain.step(WorldObservation(
        step=1, position=moved, energy=90.0, max_energy=90.0,
        visible_cells=[CellPerception(
            x=target[0], y=target[1], tile_type="wall"
        )],
        last_action_event="moved" if moved != start else "none",
        scenario_name="source_drift_adaptation",
    ))
    trust_after = brain.beliefs.get_source_trust(source_id).trust_score
    remaining = [
        claim for claim in brain.beliefs.get_trusted_claims(min_trust=0.45, current_step=1)
        if claim.source_id == source_id
    ]
    return {
        "scope": "NPCBrain.step decision-path drift adaptation; not navigation survival",
        "verified_supports_before_drift": 6,
        "trust_before_drift": round(trust_before, 6),
        "first_tick_subgoal": first.subgoal,
        "first_tick_action": first.action.value,
        "moved_position": list(moved),
        "false_claims_verified": brain.beliefs.get_source_trust(source_id).claims_contradicted,
        "trust_after_first_contradiction": round(trust_after, 6),
        "second_tick_subgoal": second.subgoal,
        "trusted_claims_remaining_from_source": len(remaining),
        "adapted_within_five_verifications": trust_after < 0.45 and len(remaining) == 0,
    }


def run(seeds: int = 60, max_steps: int = MAX_STEPS) -> Dict[str, object]:
    if seeds < 2 or max_steps < 1:
        raise ValueError("seeds must be >= 2 and max_steps must be positive")
    trusted = [_episode(seed, True, max_steps, calibrate_sources=True) for seed in range(seeds)]
    untrusted_signs = [_episode(seed, True, max_steps, calibrate_sources=False) for seed in range(seeds)]
    control = [_episode(seed, False, max_steps, calibrate_sources=False) for seed in range(seeds)]
    trusted_success = [bool(item["success"]) for item in trusted]
    untrusted_success = [bool(item["success"]) for item in untrusted_signs]
    control_success = [bool(item["success"]) for item in control]
    trusted_steps = [int(item["steps"]) for item in trusted if item["success"]]
    control_steps = [int(item["steps"]) for item in control if item["success"]]
    def outcome_counts(items: List[Dict[str, object]]) -> Dict[str, int]:
        return {name: sum(item["outcome"] == name for item in items)
                for name in ("reached", "died", "timeout")}
    return {
        "benchmark": "npc_brain_source_trust_decision_path_integration",
        "scope": (
            "NPCBrain.step decision and movement integration in a controlled 31x31 "
            "open-grid fixture with radius-3 visibility; not hardest_test.py, "
            "not hazard/energy stress, and not a general navigation claim"
        ),
        "seeds": seeds,
        "max_steps": max_steps,
        "map": {"width": SIZE, "height": SIZE, "fog_radius": FOG_RADIUS},
        "trusted_sign_policy": {
            "successes": sum(trusted_success), "total": seeds,
            "outcomes": outcome_counts(trusted),
            "mean_success_steps": round(sum(trusted_steps) / len(trusted_steps), 3) if trusted_steps else None,
            "selected_trusted_goal_first_tick": sum(
                item["first_subgoal"] == "trusted_claim_goal" for item in trusted
            ),
            "mean_honest_source_trust": round(
                sum(float(item["honest_trust"]) for item in trusted) / seeds, 6
            ),
            "mean_deceptive_source_trust": round(
                sum(float(item["deceptive_trust"]) for item in trusted) / seeds, 6
            ),
        },
        "untrusted_sign_control": {
            "successes": sum(untrusted_success), "total": seeds,
            "outcomes": outcome_counts(untrusted_signs),
            "selected_trusted_goal_first_tick": sum(
                item["first_subgoal"] == "trusted_claim_goal" for item in untrusted_signs
            ),
        },
        "no_sign_control": {
            "successes": sum(control_success), "total": seeds,
            "outcomes": outcome_counts(control),
            "mean_success_steps": round(sum(control_steps) / len(control_steps), 3) if control_steps else None,
        },
        "paired_success_test_vs_untrusted_signs": _paired_sign_test(trusted_success, untrusted_success),
        "paired_success_test_vs_no_signs": _paired_sign_test(trusted_success, control_success),
        "drift_adaptation": run_drift_adaptation(),
        "interpretation_guardrail": (
            "This measures whether calibrated claims enter NPCBrain's actual "
            "_select_subgoal path and influence NPCBrain.step movement in this "
            "controlled fixture. It does not establish superiority on the separate "
            "hardest_test.py workload or broad real-world performance."
        ),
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

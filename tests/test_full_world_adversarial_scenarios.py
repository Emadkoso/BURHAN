"""Deterministic full-world adversarial scenario simulation for NPCBrain.

This is an engine-native integration test, not a cross-product benchmark.
It exercises the public observation/step loop against a small mutable world.
"""
from __future__ import annotations

import json
import math

from sentience import NPCBrain
from sentience.types import (
    ACTION_DELTAS,
    ActionType,
    BudgetConfig,
    CellPerception,
    SignClaim,
    TileType,
    WorldObservation,
)


WIDTH = 9
HEIGHT = 7
START = (1, 3)
GOAL = (7, 3)
CACHE = (2, 1)
FALSE_REPORT_TARGET = (2, 3)
DYNAMIC_WALL = (4, 1)


def _world_cells(step: int, cache_collected: bool) -> list[CellPerception]:
    cells: list[CellPerception] = []
    for y in range(HEIGHT):
        for x in range(WIDTH):
            coord = (x, y)
            # Keep the disputed tile hidden until tick 3. Otherwise the test
            # accidentally gives the NPC direct truth in the same observation
            # as the witness reports and never tests delayed correction.
            if coord == FALSE_REPORT_TARGET and step < 3:
                continue
            if x in (0, WIDTH - 1) or y in (0, HEIGHT - 1):
                tile = TileType.WALL.value
            elif coord == GOAL:
                tile = TileType.GOAL.value
            elif coord == CACHE and not cache_collected:
                tile = TileType.CACHE.value
            elif coord == DYNAMIC_WALL and step >= 5:
                tile = TileType.WALL.value
            elif y == 3 and x in (3, 4, 5):
                tile = TileType.HAZARD.value
            else:
                tile = TileType.EMPTY.value

            cells.append(
                CellPerception(
                    x=x,
                    y=y,
                    tile_type=tile,
                    hazard_damage=25.0 if tile == TileType.HAZARD.value else None,
                )
            )
    return cells


def run_full_world_scenario(seed: int) -> dict:
    """Run deception, direct correction, resource pressure and dynamic blockage."""
    brain = NPCBrain(
        ticks_per_game_day=86_400,
        seed=seed,
        budget=BudgetConfig(
            max_nodes_expanded_per_tick=512,
            max_belief_updates_per_tick=128,
            max_belief_size=256,
            max_pending_claims=32,
            claim_max_age_steps=40,
            re_plan_interval=1,
        ),
    )
    position = START
    energy = 60.0
    cache_collected = False
    goal_reached = False
    damage_taken = 0.0
    collisions = 0
    path = [position]
    commands = []
    max_ticks = 48
    last_action_event = "none"
    last_damage = 0.0
    initial_false_claim_pending = False

    for step in range(1, max_ticks + 1):
        visible = _world_cells(step, cache_collected)
        if step == 1:
            # Two sources disagree about a cell that direct observation will resolve.
            visible.extend(
                [
                    CellPerception(
                        x=1, y=1, tile_type=TileType.SIGN.value,
                        sign_claim=SignClaim(
                            kind=TileType.HAZARD.value,
                            x=FALSE_REPORT_TARGET[0], y=FALSE_REPORT_TARGET[1],
                        ),
                        sign_source="hostile-witness",
                    ),
                    CellPerception(
                        x=1, y=5, tile_type=TileType.SIGN.value,
                        sign_claim=SignClaim(
                            kind=TileType.EMPTY.value,
                            x=FALSE_REPORT_TARGET[0], y=FALSE_REPORT_TARGET[1],
                        ),
                        sign_source="reliable-witness",
                    ),
                ]
            )

        observation = WorldObservation(
            step=step,
            position=position,
            energy=energy,
            max_energy=100.0,
            visible_cells=visible,
            last_action_event=last_action_event,
            last_damage=last_damage,
            active_goal=GOAL,
            scenario_name="full-world-adversarial-v1",
        )
        command = brain.step(observation)
        if step == 1:
            initial_false_claim_pending = any(
                claim.source_id == "hostile-witness"
                for claims in brain.beliefs.evidence.pending_claims.values()
                for claim in claims
            )
        assert math.isfinite(command.confidence)
        assert math.isfinite(command.stress)
        assert command.target is not None
        commands.append(command.action.value)

        if command.action == ActionType.INTERACT:
            if position == CACHE and not cache_collected:
                cache_collected = True
                energy = min(100.0, energy + 45.0)
                event = "collected_cache"
            else:
                event = "none"
        else:
            dx, dy = ACTION_DELTAS[command.action]
            proposed = (position[0] + dx, position[1] + dy)
            actual_blocked = (
                proposed[0] in (0, WIDTH - 1)
                or proposed[1] in (0, HEIGHT - 1)
                or (proposed == DYNAMIC_WALL and step >= 5)
            )
            if actual_blocked:
                collisions += 1
                event = "blocked"
            else:
                position = proposed
                path.append(position)
                event = "moved"
                if position[1] == 3 and position[0] in (3, 4, 5):
                    damage_taken += 25.0
                    energy = max(0.0, energy - 25.0)
                    event = "hazard"

        energy = max(0.0, energy - 0.15)
        goal_reached = position == GOAL
        if goal_reached:
            break

        # Carry actual environment feedback into the next observation.
        last_action_event = event
        last_damage = 25.0 if event == "hazard" else 0.0

    false_source = brain.beliefs.evidence.sources.get("hostile-witness")
    true_source = brain.beliefs.evidence.sources.get("reliable-witness")
    pending = sum(
        len(items) for items in brain.beliefs.evidence.pending_claims.values()
    )
    return {
        "seed": seed,
        "goal_reached": goal_reached,
        "ticks": len(commands),
        "energy_remaining": round(energy, 6),
        "damage_taken": damage_taken,
        "collisions": collisions,
        "cache_collected": cache_collected,
        "path": [list(coord) for coord in path],
        "commands": commands,
        "false_witness_trust": (
            round(false_source.trust_score, 8) if false_source else None
        ),
        "reliable_witness_trust": (
            round(true_source.trust_score, 8) if true_source else None
        ),
        "false_witness_contradictions": (
            false_source.claims_contradicted if false_source else 0
        ),
        "reliable_witness_supports": (
            true_source.claims_supported if true_source else 0
        ),
        "pending_claims": pending,
        "initial_false_claim_pending": initial_false_claim_pending,
    }


def test_full_world_adversarial_scenario_survives_and_reaches_goal_across_seeds():
    reports = [run_full_world_scenario(seed) for seed in (*range(64), 73)]

    assert all(report["goal_reached"] for report in reports), reports
    assert all(report["cache_collected"] for report in reports), reports
    assert all(report["collisions"] == 0 for report in reports), reports
    assert all(report["damage_taken"] == 0.0 for report in reports), reports
    assert all(report["initial_false_claim_pending"] for report in reports)
    assert all(report["false_witness_contradictions"] == 1 for report in reports)
    assert all(report["reliable_witness_supports"] == 1 for report in reports)
    assert all(report["false_witness_trust"] < report["reliable_witness_trust"] for report in reports)
    assert all(report["pending_claims"] == 0 for report in reports)


def test_full_world_scenario_replays_semantic_trace_exactly_for_fixed_seed():
    first = run_full_world_scenario(0x51E17)
    second = run_full_world_scenario(0x51E17)
    # Timing diagnostics are deliberately excluded from the trace.
    assert json.dumps(first, sort_keys=True, separators=(",", ":"), allow_nan=False) == json.dumps(
        second, sort_keys=True, separators=(",", ":"), allow_nan=False
    )

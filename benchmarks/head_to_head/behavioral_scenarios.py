"""Preregistered SENTIENCE behavioral fixtures with explicit expected outcomes.

These are native component/behavior tests, not cross-engine head-to-head scores.
"""
from __future__ import annotations

from typing import Any

from sentience.anti_stuck import AntiStuckMonitor
from sentience.brain import NPCBrain
from sentience.homeostasis import HomeostasisController
from sentience.types import (
    CellPerception,
    SignClaim,
    TileType,
    WorldObservation,
)

SCENARIO_IDS = (
    "conflicting-witnesses-v1",
    "partial-observation-v1",
    "survival-goal-conflict-v1",
    "stuck-recovery-v1",
)


def run_conflicting_witnesses() -> dict[str, Any]:
    """Two witnesses disagree about one tile; direct observation adjudicates."""
    from sentience.beliefs import BeliefStore

    store = BeliefStore()
    reports = [
        CellPerception(
            x=0, y=0, tile_type=TileType.SIGN.value,
            sign_claim=SignClaim(kind=TileType.HAZARD.value, x=1, y=0),
            sign_source="witness_false",
        ),
        CellPerception(
            x=0, y=1, tile_type=TileType.SIGN.value,
            sign_claim=SignClaim(kind=TileType.EMPTY.value, x=1, y=0),
            sign_source="witness_true",
        ),
    ]
    store.update_from_observation(step=1, visible_cells=reports)
    store.update_from_observation(
        step=2,
        visible_cells=[CellPerception(x=1, y=0, tile_type=TileType.EMPTY.value)],
    )
    false_source = store.get_source_trust("witness_false")
    true_source = store.get_source_trust("witness_true")
    result = {
        "scenario_id": "conflicting-witnesses-v1",
        "actual_tile": TileType.EMPTY.value,
        "false_witness_trust": round(false_source.trust_score, 6),
        "true_witness_trust": round(true_source.trust_score, 6),
        "false_witness_contradictions": false_source.claims_contradicted,
        "true_witness_supports": true_source.claims_supported,
        "pending_claims": sum(len(items) for items in store.evidence.pending_claims.values()),
    }
    result["expected"] = {
        "false_witness_trust_below_default": True,
        "true_witness_trust_above_default": True,
        "all_claims_resolved": True,
    }
    result["pass"] = (
        false_source.trust_score < EvidenceDefault
        and true_source.trust_score > EvidenceDefault
        and result["pending_claims"] == 0
        and false_source.claims_contradicted == 1
        and true_source.claims_supported == 1
    )
    return result


EvidenceDefault = 0.35


def run_partial_observation() -> dict[str, Any]:
    """An empty visible set must preserve uncertainty and favor exploration."""
    brain = NPCBrain(ticks_per_game_day=86400, seed=7)
    observation = WorldObservation(
        step=1, position=(0, 0), energy=100.0, max_energy=100.0,
        visible_cells=[], scenario_name="partial-observation-v1",
    )
    unknown_ratio = brain.compute_local_unknown_ratio(observation)
    controller = HomeostasisController(max_energy=100.0)
    controller.update(
        energy=100.0, last_event="none", last_damage=0.0,
        belief_ratio=0.0, unknown_ratio=unknown_ratio, goal_progress=0.1,
    )
    prefer_explore = controller.should_prefer_explore()
    return {
        "scenario_id": "partial-observation-v1",
        "visible_cell_count": 0,
        "local_unknown_ratio": unknown_ratio,
        "prefer_explore": prefer_explore,
        "expected": {"local_unknown_ratio": 1.0, "prefer_explore": True},
        "pass": unknown_ratio == 1.0 and prefer_explore is True,
    }


def run_survival_goal_conflict() -> dict[str, Any]:
    """Low energy and a known cache must outrank the active distant goal."""
    from sentience.types import WorldObservation

    brain = NPCBrain(ticks_per_game_day=86400, seed=7)
    brain.beliefs.update_from_observation(
        step=1,
        visible_cells=[
            CellPerception(x=2, y=0, tile_type=TileType.CACHE.value),
            CellPerception(x=6, y=0, tile_type=TileType.GOAL.value),
        ],
    )
    brain.homeostasis.update(
        energy=30.0, last_event="moved", last_damage=0.0,
        belief_ratio=0.02, unknown_ratio=0.2, goal_progress=0.1,
    )
    observation = WorldObservation(
        step=2, position=(0, 0), energy=30.0, max_energy=100.0,
        active_goal=(6, 0), scenario_name="survival-goal-conflict-v1",
    )
    selected_subgoal, selected_target = brain._select_subgoal(observation)
    return {
        "scenario_id": "survival-goal-conflict-v1",
        "energy_ratio": brain.homeostasis.state.energy_ratio,
        "active_goal": [6, 0],
        "known_cache": [2, 0],
        "selected_subgoal": selected_subgoal,
        "selected_target": list(selected_target) if selected_target is not None else None,
        "expected": {"selected_subgoal": "cache", "selected_target": [2, 0]},
        "pass": selected_subgoal == "cache" and selected_target == (2, 0),
    }


def run_stuck_recovery() -> dict[str, Any]:
    """A stationary NPC is detected as stuck and its failed target is blacklisted."""
    monitor = AntiStuckMonitor(stall_threshold=3, oscillation_window=6)
    for step in range(3):
        monitor.record_step(
            step=step, position=(2, 2), blocked=False, path_failed=False,
        )
    stuck = monitor.is_stuck()
    directive = monitor.trigger_escape(
        current_pos=(2, 2), failed_target=(2, 3), step=3, ttl=5,
    )
    blacklisted_during_ttl = monitor.is_blacklisted((2, 3), step=4)
    blacklist_expired = not monitor.is_blacklisted((2, 3), step=8)
    return {
        "scenario_id": "stuck-recovery-v1",
        "stuck_detected": stuck,
        "escape_activated": directive.is_escaping,
        "blacklisted_during_ttl": blacklisted_during_ttl,
        "blacklist_expired": blacklist_expired,
        "expected": {
            "stuck_detected": True,
            "escape_activated": True,
            "blacklisted_during_ttl": True,
            "blacklist_expired": True,
        },
        "pass": stuck and directive.is_escaping and blacklisted_during_ttl and blacklist_expired,
    }


def run_behavioral_scenario_suite() -> dict[str, Any]:
    cases = [
        run_conflicting_witnesses(),
        run_partial_observation(),
        run_survival_goal_conflict(),
        run_stuck_recovery(),
    ]
    return {
        "schema_version": "1.0",
        "suite_id": "sentience-core-behavioral-v1",
        "coverage_kind": "native_component_behavior_fixtures",
        "case_count": len(cases),
        "passed": sum(case["pass"] for case in cases),
        "failed": [case["scenario_id"] for case in cases if not case["pass"]],
        "cross_engine_status": "not_comparable",
        "cases": cases,
    }

"""NPCBrain: Main unified cognitive interface for SENTIENCE SDK.

Execution loop:
RECEIVE -> UNDERSTAND -> BELIEVE -> PLAN -> EXECUTE -> OBSERVE -> DETECT ERROR -> REPAIR -> VERIFY -> LEARN
"""

from __future__ import annotations

import json
import math
import random
import re
import sys
import threading
import time
from collections import deque
from contextlib import nullcontext
from copy import deepcopy
from pathlib import Path
from typing import Any, Deque, Dict, List, Optional, Set, Tuple
from dataclasses import dataclass

from sentience.anti_stuck import AntiStuckMonitor
from sentience.al_mizan import AlMizanGovernance, EvidenceItem
from sentience.audit import AuditTrail
from sentience.beliefs import BeliefStore, PendingClaim
from sentience.homeostasis import HomeostasisController
from sentience.meta import MetaMonitor
from sentience.navigator import Navigator
from sentience.prediction import PredictionEngine
from sentience.self_model import ScenarioStats, SelfModel
from sentience.tii import TIIEngine
from sentience.types import (
    ACTION_DELTAS,
    DELTA_TO_ACTION,
    ActionType,
    BeliefCell,
    BudgetConfig,
    Coord,
    NPCCommand,
    PredictionErrorResult,
    PredictionRecord,
    SignClaim,
    SourceTrust,
    TileType,
    WorldObservation,
)


@dataclass(frozen=True)
class Subgoal:
    kind: str
    cell: Coord
    priority: int
    set_at_step: int


class NPCBrain:
    """Zero-dependency behavioral brain for game NPCs."""

    def __init__(
        self,
        *,
        ticks_per_game_day: int,
        seed: int = 42,
        max_energy: float = 100.0,
        budget: Optional[BudgetConfig] = None,
        decision_log_path: Optional[str] = None,
        prediction_log_path: Optional[str] = None,
        persist_trust: bool = True,
        thread_safe: bool = False,
    ) -> None:
        self.rng = random.Random(seed)
        self.seed = seed
        self.budget = budget or BudgetConfig()
        self.persist_trust = persist_trust
        self.thread_safe = thread_safe
        self._lock = threading.RLock() if thread_safe else nullcontext()

        self.beliefs = BeliefStore(self.budget)
        self.homeostasis = HomeostasisController(max_energy=max_energy)
        self.navigator = Navigator(self.budget)
        self.anti_stuck = AntiStuckMonitor()
        err_cap = 0 if (self.budget.unbounded or self.budget.max_error_history <= 0) else self.budget.max_error_history
        out_cap = 0 if (self.budget.unbounded or self.budget.max_prediction_outcomes <= 0) else self.budget.max_prediction_outcomes
        self.prediction = PredictionEngine(log_path=prediction_log_path, max_error_history=err_cap)
        self.self_model = SelfModel(max_prediction_outcomes=out_cap)
        self.meta = MetaMonitor()
        self.tii = TIIEngine(ticks_per_game_day=ticks_per_game_day, seed=seed)
        # Governance is an audit layer: it never blocks deterministic game actions.
        self.al_mizan_governance = AlMizanGovernance()
        self._last_evidence_assessment: Optional[Dict[str, Any]] = None

        self.decision_log_path = Path(decision_log_path) if decision_log_path else None
        if self.decision_log_path is not None:
            self.decision_log_path.parent.mkdir(parents=True, exist_ok=True)

        self.demoted_goals: Set[Coord] = set()
        self.last_energy: float = max_energy
        self.last_target: Optional[Coord] = None
        self.last_tick_time_ms: float = 0.0
        tick_cap = None if (self.budget.unbounded or self.budget.max_tick_history <= 0) else self.budget.max_tick_history
        self.tick_times_ms: Deque[float] = deque(maxlen=tick_cap)
        self.total_ticks: int = 0
        self._episode_false_trust: int = 0
        self.known_hazard_cells: Set[Coord] = set()
        self._safety_blocked_hits: int = 0
        self._active_destination: Optional[Coord] = None
        self._active_subgoal: Optional[str] = None
        self._position_history: Deque[Coord] = deque(maxlen=3)
        self._last_tick_was_safety_redirect: bool = False
        self._last_safe_astar_redirected: bool = False
        self._last_local_astar_nodes: int = 0
        self._oscillation_blacklist_hits: int = 0
        self._last_oscillation_blacklist_used: bool = False
        self._active_goal: Optional[Subgoal] = None
        self._active_goal_expires_at: int = 0
        self._goal_switch_count: int = 0
        self._goal_switch_steps: Deque[int] = deque(maxlen=20)
        self._goal_lock_until: int = 0
        self._goal_changed_this_tick: bool = False
        self._switch_rejected_reason: Optional[str] = None
        self._goal_thrash_lock_active: bool = False
        self._goal_invalidated_pending: bool = False
        self._last_plan_reused: bool = False
        self._last_plan_len: int = 0
        self._resource_strategy: str = "UNSET"
        self._resource_reserve: float = 15.0
        self._safe_dist_to_goal: Optional[int] = None
        self._safe_dist_to_nearest_cache: Optional[int] = None
        self._win_feasible: bool = False
        self._cache_feasible: bool = False
        self._viability_lost_reason: Optional[str] = None
        self._infeasible_rejections_count: int = 0
        self._last_viability_check_step: int = -1
        self._gamble_active: bool = False
        self._gamble_burst_remaining: int = 0
        self._gamble_frontier_score: Optional[float] = None
        self._gamble_exit_reason: Optional[str] = None
        self._consecutive_wait_count: int = 0
        self._anti_freeze_triggered: bool = False
        self._dignity_active: bool = False
        self._dignity_reason: Optional[str] = None
        self._dignity_final_win_attempt: bool = False

    def reset_episode(self, max_energy: float = 100.0, preserve_sources: Optional[bool] = None) -> None:
        """Reset episode-local state while optionally preserving learned source trust and long-term learning."""
        keep = self.persist_trust if preserve_sources is None else preserve_sources
        saved_sources = self.beliefs.evidence.sources if keep else {}

        self.beliefs = BeliefStore(self.budget)
        if keep and saved_sources:
            self.beliefs.evidence.sources = saved_sources

        self.homeostasis = HomeostasisController(max_energy=max_energy)
        self.navigator.reset_episode()
        self.anti_stuck = AntiStuckMonitor()
        self.prediction.reset_episode()
        self.meta.reset_episode()
        self.tii.reset_episode()
        self._last_evidence_assessment = None
        self.demoted_goals.clear()
        self.last_energy = max_energy
        self.last_target = None
        self._episode_false_trust = 0
        self.known_hazard_cells.clear()
        self._safety_blocked_hits = 0
        self._active_destination = None
        self._active_subgoal = None
        self._position_history.clear()
        self._last_tick_was_safety_redirect = False
        self._last_safe_astar_redirected = False
        self._last_local_astar_nodes = 0
        self._oscillation_blacklist_hits = 0
        self._last_oscillation_blacklist_used = False
        self._active_goal = None
        self._active_goal_expires_at = 0
        self._goal_switch_count = 0
        self._goal_switch_steps.clear()
        self._goal_lock_until = 0
        self._goal_changed_this_tick = False
        self._switch_rejected_reason = None
        self._goal_thrash_lock_active = False
        self._goal_invalidated_pending = False
        self._last_plan_reused = False
        self._last_plan_len = 0
        self._resource_strategy = "UNSET"
        self._resource_reserve = 15.0
        self._safe_dist_to_goal = None
        self._safe_dist_to_nearest_cache = None
        self._win_feasible = False
        self._cache_feasible = False
        self._viability_lost_reason = None
        self._infeasible_rejections_count = 0
        self._last_viability_check_step = -1
        self._gamble_active = False
        self._gamble_burst_remaining = 0
        self._gamble_frontier_score = None
        self._gamble_exit_reason = None
        self._consecutive_wait_count = 0
        self._anti_freeze_triggered = False
        self._dignity_active = False
        self._dignity_reason = None
        self._dignity_final_win_attempt = False

    def compute_local_unknown_ratio(self, obs: WorldObservation) -> float:
        """Compute local uncertainty over the local neighborhood around obs.position,
        strictly separated from global historical memory."""
        r = max(1, self.budget.local_uncertainty_radius)
        local_total = (2 * r + 1) ** 2
        px, py = obs.position
        cells = self.beliefs.cells
        if not cells:
            return 1.0

        # Choose faster scan: iterate local window if smaller than total cells, else iterate cells
        if len(cells) >= local_total:
            local_known = 0
            for dx in range(-r, r + 1):
                nx = px + dx
                for dy in range(-r, r + 1):
                    if (nx, py + dy) in cells:
                        local_known += 1
        else:
            local_known = 0
            for cx, cy in cells:
                if abs(cx - px) <= r and abs(cy - py) <= r:
                    local_known += 1

        if not obs.visible_cells and local_known == 0:
            return 1.0
        return max(0.0, min(1.0, 1.0 - (local_known / float(local_total))))

    def _sanitize_observation(self, obs: WorldObservation) -> WorldObservation:
        energy = obs.energy if (isinstance(obs.energy, (int, float)) and math.isfinite(obs.energy)) else 0.0
        max_e = obs.max_energy if (isinstance(obs.max_energy, (int, float)) and math.isfinite(obs.max_energy) and obs.max_energy > 0.0) else 100.0
        dmg = obs.last_damage if (isinstance(obs.last_damage, (int, float)) and math.isfinite(obs.last_damage) and obs.last_damage >= 0.0) else 0.0
        pos = (int(obs.position[0]), int(obs.position[1]))
        vis = obs.visible_cells if obs.visible_cells is not None else []
        goal = (int(obs.active_goal[0]), int(obs.active_goal[1])) if obs.active_goal is not None else None
        return WorldObservation(
            step=int(obs.step),
            position=pos,
            energy=max(0.0, energy),
            max_energy=max_e,
            visible_cells=vis,
            last_action_event=str(obs.last_action_event or "none"),
            last_damage=dmg,
            active_goal=goal,
            has_key=bool(obs.has_key),
            goal_reached=bool(obs.goal_reached),
            scenario_name=str(obs.scenario_name or "default"),
        )

    def step(self, obs: WorldObservation) -> NPCCommand:
        with self._lock:
            self.tii.advance_tick()
            clean_obs = self._sanitize_observation(obs)
            self._position_history.append(clean_obs.position)
            return self._step_unlocked(clean_obs)

    def step_cached_fast(self, obs: WorldObservation) -> NPCCommand:
        """Fast-path continuation for StaggeredScheduler when cached path is valid."""
        with self._lock:
            self.tii.advance_tick()
            obs = self._sanitize_observation(obs)
            self._position_history.append(obs.position)
            t0 = time.perf_counter()
            self._register_visible_hazards(obs)
            critical_event = (
                self._gamble_active
                or obs.goal_reached
                or obs.last_action_event not in ("none", "moved")
                or obs.active_goal != self.navigator.cached_goal
            )
            observed_cache = False
            for cell in obs.visible_cells:
                coord = (cell.x, cell.y)
                known = self.beliefs.get(coord)
                if cell.tile_type == TileType.CACHE.value:
                    observed_cache = True
                if known is None:
                    if (
                        cell.tile_type
                        in (
                            TileType.WALL.value,
                            TileType.HAZARD.value,
                            TileType.DOOR.value,
                            TileType.GATE.value,
                            TileType.PIT.value,
                            TileType.CACHE.value,
                        )
                        or cell.overlay is not None
                    ):
                        critical_event = True
                elif (
                    known.tile_type != cell.tile_type
                    or known.overlay != cell.overlay
                    or known.gate_open != cell.gate_open
                    or known.relay_active != cell.relay_active
                    or (
                        cell.hazard_damage is not None
                        and cell.hazard_damage != known.observed_damage
                    )
                ):
                    critical_event = True

            max_hazard_damage = self.prediction.learned_hazard_cost
            for coord in self.beliefs.special_coords[TileType.HAZARD.value]:
                cell = self.beliefs.cells.get(coord)
                if cell is not None:
                    max_hazard_damage = max(max_hazard_damage, cell.observed_damage)
            low_energy = self.homeostasis.state.max_energy > 0.0 and (
                obs.energy / self.homeostasis.state.max_energy < 0.7
            )
            known_cache = bool(self.beliefs.special_coords[TileType.CACHE.value])
            if (
                critical_event
                or obs.energy <= max_hazard_damage
                or (low_energy and (observed_cache or known_cache))
            ):
                return self._step_unlocked(obs)

            idx = self.navigator._cached_index.get(obs.position)
            path = self.navigator.cached_path
            if (
                path is not None
                and idx is not None
                and idx + 1 < len(path)
                and not self.beliefs.boundary_changed
                and self.beliefs.is_passable(path[idx + 1], has_key=obs.has_key)
                and not self.anti_stuck.is_blacklisted(path[idx + 1], obs.step)
            ):
                next_pos = path[idx + 1]
                action = DELTA_TO_ACTION.get((next_pos[0] - obs.position[0], next_pos[1] - obs.position[1]), ActionType.WAIT)
                return self._build_command(
                    action=action,
                    target=next_pos,
                    intent_reason="cached_staggered_step",
                    is_escaping=False,
                    algorithm="A*_CACHED",
                    nodes_expanded=0,
                    subgoal="cached",
                    info_loss=False,
                    t0=t0,
                    obs=obs,
                )
            return self._step_unlocked(obs)

    def _step_unlocked(self, obs: WorldObservation) -> NPCCommand:
        t0 = time.perf_counter()

        # 1. RECEIVE & OBSERVE: Evaluate previous prediction against current observation
        obs_cell = None
        px, py = obs.position
        for c in obs.visible_cells:
            if c.x == px and c.y == py:
                obs_cell = c
                break
        observed_tile = obs_cell.tile_type if obs_cell else None
        pred_err = self.prediction.evaluate_observation(
            step=obs.step,
            actual_pos=obs.position,
            last_action_event=obs.last_action_event,
            actual_damage=obs.last_damage,
            observed_tile=observed_tile,
        )

        # 2. DETECT ERROR & REPAIR / LEARN
        err_val = 0.0
        source_err_signal = False
        if pred_err is not None:
            err_val = pred_err.prediction_error
            self.self_model.record_prediction_outcome(
                predicted_prob=self.homeostasis.state.confidence,
                actual_success=(pred_err.cause == "none"),
            )
            if pred_err.cause == "belief_error":
                self.beliefs.lower_confidence(pred_err.expected_pos, factor=0.5)
            elif pred_err.cause == "source_error" and pred_err.source_id:
                self.beliefs.evidence.contradict_source(pred_err.source_id)
                self._episode_false_trust += 1
                source_err_signal = True

        self._goal_changed_this_tick = False
        self._switch_rejected_reason = None
        self._viability_lost_reason = None
        self._last_plan_reused = False
        self._last_plan_len = 0
        self._gamble_exit_reason = None
        # 3. BELIEVE: register hazards before any planner or fallback can run.
        known_goals_before = set(self.beliefs.special_coords[TileType.GOAL.value])
        known_caches_before = set(self.beliefs.special_coords[TileType.CACHE.value])
        self._register_visible_hazards(obs)
        b_stats = self.beliefs.update_from_observation(obs.step, obs.visible_cells)
        b_stats["new_goal_observed"] = int(any(
            c.tile_type == TileType.GOAL.value and (c.x, c.y) not in known_goals_before
            for c in obs.visible_cells
        ))
        b_stats["new_cache_observed"] = int(any(
            c.tile_type == TileType.CACHE.value and (c.x, c.y) not in known_caches_before
            for c in obs.visible_cells
        ))
        has_contradiction = b_stats["contradictions"] > 0
        has_source_contradiction = source_err_signal or (b_stats.get("source_contradictions", 0) > 0)

        # 4. UNDERSTAND: Update Homeostasis (local uncertainty separated from global memory)
        energy_drop = max(0.0, self.last_energy - obs.energy)
        self.last_energy = obs.energy
        unknown_ratio = self.compute_local_unknown_ratio(obs)
        goal_progress = 1.0 if obs.goal_reached else (0.5 if obs.has_key else 0.1)

        self.homeostasis.update(
            energy=obs.energy,
            last_event=obs.last_action_event,
            last_damage=obs.last_damage,
            belief_ratio=self.beliefs.memory_pressure(),
            unknown_ratio=unknown_ratio,
            goal_progress=goal_progress,
            prediction_error=err_val,
        )

        # Consolidation if memory pressure > 0.8
        if self.homeostasis.needs_consolidation():
            self.beliefs.consolidate(goal=obs.active_goal, keep_ratio=0.7)

        # Update Anti-Stuck
        blocked = obs.last_action_event == "blocked"
        self.anti_stuck.record_step(
            step=obs.step,
            position=obs.position,
            blocked=blocked,
            path_failed=False,
        )
        # A blocked action invalidates the attempted next cell immediately.
        # Keep the blacklist local and short-lived so dynamic worlds can reopen it.
        if blocked and self.last_target is not None and self.last_target != obs.position:
            self.anti_stuck.blacklist[self.last_target] = obs.step + 5
            self.navigator.cached_path = None

        # 5. Goal commitment: select only on explicit world/goal events.
        subgoal_name, target_coord = self._update_active_goal(obs, b_stats)

        # Check documented hazard damage
        hazard_dmg = self.prediction.learned_hazard_cost
        for coord in self.beliefs.special_coords[TileType.HAZARD.value]:
            cell = self.beliefs.cells.get(coord)
            if cell is not None:
                hazard_dmg = max(hazard_dmg, cell.observed_damage)
        hazard_mult = self.homeostasis.hazard_multiplier(
            documented_hazard_damage=hazard_dmg if self.homeostasis.state.energy <= hazard_dmg else 0.0
        )

        # 6. PLAN: Budgeted A* or BFS
        plan_res = None
        if target_coord is not None:
            if target_coord == obs.position:
                return self._build_command(
                    action=ActionType.INTERACT,
                    target=target_coord,
                    intent_reason=f"interact_{subgoal_name}",
                    is_escaping=False,
                    algorithm="INTERACT",
                    nodes_expanded=0,
                    subgoal=subgoal_name,
                    info_loss=False,
                    t0=t0,
                    obs=obs,
                )

            plan_res = self.navigator.plan(
                start=obs.position,
                goal=target_coord,
                belief_store=self.beliefs,
                step=obs.step,
                has_key=obs.has_key,
                hazard_cost=self.prediction.learned_hazard_cost,
                crack_cost=self.prediction.learned_crack_cost,
                hazard_multiplier=hazard_mult,
                anti_stuck=self.anti_stuck,
                force_replan=blocked or self.beliefs.boundary_changed,
            )

        astar_failed = target_coord is not None and (plan_res is None or plan_res.path is None or len(plan_res.path) < 2)
        if astar_failed and self._active_goal is not None:
            self._goal_invalidated_pending = True
        if plan_res is not None:
            self._last_plan_reused = not plan_res.replanned
            self._last_plan_len = len(plan_res.path or [])

        # 7. META-AWARENESS (mu_t)
        est_steps = (
            abs(px - target_coord[0]) + abs(py - target_coord[1])
            if target_coord
            else 10
        )
        meta_int = self.meta.evaluate(
            is_stuck=self.anti_stuck.is_stuck(),
            has_contradiction=has_contradiction,
            astar_failed=astar_failed,
            energy=obs.energy,
            max_energy=obs.max_energy,
            energy_drop_rate=max(1.0, energy_drop),
            estimated_steps_to_goal=est_steps,
            confidence=self.homeostasis.state.confidence,
            has_source_contradiction=has_source_contradiction,
        )

        if meta_int.should_demote_goal and target_coord is not None:
            self.demoted_goals.add(target_coord)
            self.navigator.cached_path = None

        is_escaping = False
        if meta_int.should_activate_escape:
            ttl = self.homeostasis.recommended_blacklist_ttl(base_ttl=5)
            failed_next = self.last_target
            self.anti_stuck.trigger_escape(
                current_pos=obs.position,
                failed_target=failed_next,
                step=obs.step,
                ttl=ttl,
            )
            is_escaping = True

            bfs_res = self.navigator.find_frontier_bfs(
                start=obs.position,
                belief_store=self.beliefs,
                has_key=obs.has_key,
                anti_stuck=self.anti_stuck,
                step=obs.step,
                block_hazards=True,
            )
            frontier_ok = False
            if bfs_res.path is not None and len(bfs_res.path) >= 2:
                _, available, _ = self._rvk_metrics(obs)
                frontier_target = bfs_res.path[-1]
                frontier_ok, _ = self._rvk_target_feasible(obs, "frontier", frontier_target, available)
                if frontier_ok:
                    self._active_subgoal = "frontier"
                    self._active_destination = frontier_target
                    if self._active_goal is None or self._active_goal.kind != "frontier":
                        self._commit_active_goal("frontier", frontier_target, obs.step, invalidated=True)
                    next_pos = bfs_res.path[1]
                    action = DELTA_TO_ACTION.get((next_pos[0] - px, next_pos[1] - py), ActionType.WAIT)
                    return self._build_command(
                        action=action,
                        target=next_pos,
                        intent_reason="escape_stuck_bfs_frontier",
                        is_escaping=True,
                        algorithm="ESCAPE",
                        nodes_expanded=bfs_res.nodes_expanded + (plan_res.nodes_expanded if plan_res else 0),
                        subgoal="frontier",
                        info_loss=False,
                        t0=t0,
                        obs=obs,
                    )
            if not frontier_ok:
                safe_neighbors = self._safe_neighbors(obs.position, obs.has_key, obs.step)
                _, available, _ = self._rvk_metrics(obs)
                safe_neighbors = [cell for cell in safe_neighbors
                                  if self._rvk_target_feasible(obs, "frontier", cell, available)[0]]
                if safe_neighbors:
                    next_pos = self.rng.choice(safe_neighbors)
                    action = DELTA_TO_ACTION[(next_pos[0] - px, next_pos[1] - py)]
                    return self._build_command(
                        action=action,
                        target=next_pos,
                        intent_reason="escape_stuck_random_safe",
                        is_escaping=True,
                        algorithm="ESCAPE",
                        nodes_expanded=(plan_res.nodes_expanded if plan_res else 0),
                        subgoal="escape",
                        info_loss=False,
                        t0=t0,
                        obs=obs,
                    )

        # Normal execution from A* path
        if plan_res is not None and plan_res.path is not None and len(plan_res.path) >= 2:
            next_pos = plan_res.path[1]
            action = DELTA_TO_ACTION.get((next_pos[0] - px, next_pos[1] - py), ActionType.WAIT)
            self.beliefs.acknowledge_boundary_change()
            return self._build_command(
                action=action,
                target=next_pos,
                intent_reason=f"navigate_to_{subgoal_name}",
                is_escaping=is_escaping,
                algorithm=plan_res.algorithm,
                nodes_expanded=plan_res.nodes_expanded,
                subgoal=subgoal_name,
                info_loss=plan_res.info_loss,
                t0=t0,
                obs=obs,
            )

        # Fallback: BFS to unknown frontier
        bfs_res = self.navigator.find_frontier_bfs(
            start=obs.position,
            belief_store=self.beliefs,
            has_key=obs.has_key,
            anti_stuck=self.anti_stuck,
            step=obs.step,
            block_hazards=True,
        )
        if bfs_res.path is not None and len(bfs_res.path) >= 2:
            _, available, _ = self._rvk_metrics(obs)
            frontier_target = bfs_res.path[-1]
            frontier_ok, _ = self._rvk_target_feasible(obs, "frontier", frontier_target, available)
            if frontier_ok:
                self._active_subgoal = "frontier"
                self._active_destination = frontier_target
                if self._active_goal is None or self._active_goal.kind != "frontier":
                    self._commit_active_goal("frontier", frontier_target, obs.step, invalidated=True)
                next_pos = bfs_res.path[1]
                action = DELTA_TO_ACTION.get((next_pos[0] - px, next_pos[1] - py), ActionType.WAIT)
                self.beliefs.acknowledge_boundary_change()
                return self._build_command(
                    action=action,
                    target=next_pos,
                    intent_reason="explore_unknown_frontier",
                    is_escaping=is_escaping,
                    algorithm="BFS",
                    nodes_expanded=bfs_res.nodes_expanded + (plan_res.nodes_expanded if plan_res else 0),
                    subgoal="frontier",
                    info_loss=False,
                    t0=t0,
                    obs=obs,
                )

        # Safe neighbor or WAIT
        safe_neighbors = self._safe_neighbors(obs.position, obs.has_key, obs.step)
        _, available, _ = self._rvk_metrics(obs)
        safe_neighbors = [cell for cell in safe_neighbors
                          if self._rvk_target_feasible(obs, "frontier", cell, available)[0]]
        if safe_neighbors:
            next_pos = self.rng.choice(safe_neighbors)
            action = DELTA_TO_ACTION[(next_pos[0] - px, next_pos[1] - py)]
            return self._build_command(
                action=action,
                target=next_pos,
                intent_reason="fallback_safe_step",
                is_escaping=is_escaping,
                algorithm="BFS",
                nodes_expanded=(plan_res.nodes_expanded if plan_res else 0),
                subgoal="unknown",
                info_loss=False,
                t0=t0,
                obs=obs,
            )

        return self._build_command(
            action=ActionType.WAIT,
            target=obs.position,
            intent_reason="wait_no_valid_move",
            is_escaping=is_escaping,
            algorithm="WAIT",
            nodes_expanded=(plan_res.nodes_expanded if plan_res else 0),
            subgoal="wait",
            info_loss=False,
            t0=t0,
            obs=obs,
        )

    def _select_subgoal(self, obs: WorldObservation) -> Tuple[str, Optional[Coord]]:
        """Select subgoal in priority: key -> cache -> goal -> frontier -> unknown (O(1) indexed)."""
        special = self.beliefs.special_coords
        demoted = self.demoted_goals
        px, py = obs.position

        def nearest(coords_iter) -> Optional[Coord]:
            best = None
            best_d = 10**9
            for c in coords_iter:
                if c in demoted:
                    continue
                d = abs(c[0] - px) + abs(c[1] - py)
                if d < best_d:
                    best_d = d
                    best = c
            return best

        caches_set = special[TileType.CACHE.value]
        keys_set = special[TileType.KEY.value] if not obs.has_key else ()
        goals_set = special[TileType.GOAL.value]

        # If energy is low and cache is known, prioritize cache
        if self.homeostasis.state.energy_ratio < 0.45 and caches_set:
            c = nearest(caches_set)
            if c is not None:
                return "cache", c

        # If key needed and known
        if not obs.has_key and keys_set:
            k = nearest(keys_set)
            if k is not None:
                return "key", k

        has_known_goal = any(g not in demoted for g in goals_set) or (
            obs.active_goal is not None and obs.active_goal not in demoted
        )

        # Once the key is acquired, route through a known door before searching
        # for the still-hidden goal inside the sealed room.
        if obs.has_key and not has_known_goal:
            doors = (c for c, cell in self.beliefs.cells.items() if cell.tile_type == TileType.DOOR.value)
            door = nearest(doors)
            if door is not None:
                return "door", door

        # If uncertainty > 0.7 and no direct goal seen, prefer exploration
        if self.homeostasis.should_prefer_explore() and not has_known_goal:
            return "frontier", None

        if caches_set and self.homeostasis.state.energy_ratio < 0.7:
            c = nearest(caches_set)
            if c is not None:
                return "cache", c

        if has_known_goal:
            candidates = [g for g in goals_set if g not in demoted]
            if obs.active_goal is not None and obs.active_goal not in demoted and obs.active_goal not in goals_set:
                candidates.append(obs.active_goal)
            g = nearest(candidates)
            if g is not None:
                return "goal", g

        relays_set = special[TileType.RELAY.value]
        if relays_set:
            inactive_relays = [
                r for r in relays_set
                if r not in demoted and (rc := self.beliefs.cells.get(r)) is not None and rc.relay_active is False
            ]
            if inactive_relays:
                return "relay", nearest(inactive_relays)

        # Check trusted sign claims (aging stale claims first)
        trusted = self.beliefs.get_trusted_claims(min_trust=0.45, current_step=obs.step)
        for pc in trusted:
            if pc.claimed_kind in ("goal", "key", "cache") and pc.coord not in demoted:
                return f"trusted_claim_{pc.claimed_kind}", pc.coord

        return "frontier", None


    @staticmethod
    def _goal_priority(kind: str) -> int:
        if kind == "cache":
            return 5  # SURVIVAL
        if kind == "key" or kind == "trusted_claim_key":
            return 4
        if kind == "door":
            return 3
        if kind == "goal" or kind == "trusted_claim_goal":
            return 2
        return 1  # EXPLORE / relay / frontier

    def _goal_is_invalid(self, obs: WorldObservation) -> bool:
        goal = self._active_goal
        if goal is None or obs.goal_reached:
            return True
        if goal.cell == obs.position:
            return True
        if goal.kind in ("key", "trusted_claim_key") and obs.has_key:
            return True
        if goal.cell in self.demoted_goals:
            return True
        cell = self.beliefs.get(goal.cell)
        if cell is not None:
            if cell.tile_type in (TileType.WALL.value, TileType.PIT.value):
                return True
            if cell.tile_type == TileType.DOOR.value and not obs.has_key:
                return True
            if cell.tile_type == TileType.GATE.value and not cell.gate_open:
                return True
        return False

    def _commit_active_goal(self, kind: str, cell: Coord, step: int, invalidated: bool = False) -> None:
        previous = self._active_goal
        if previous is not None and previous.kind == kind and previous.cell == cell:
            return
        self._active_goal = Subgoal(kind, cell, self._goal_priority(kind), step)
        self._active_goal_expires_at = 0
        self._active_destination = cell
        self._active_subgoal = kind
        self._goal_changed_this_tick = True
        self._goal_switch_count += 1
        self._goal_switch_steps.append(step)
        while self._goal_switch_steps and step - self._goal_switch_steps[0] > 20:
            self._goal_switch_steps.popleft()
        if len(self._goal_switch_steps) >= 3:
            self._goal_lock_until = max(self._goal_lock_until, step + 30)
        self._goal_invalidated_pending = False
        self.navigator.cached_path = None
        self.navigator._cached_index.clear()

    def _gamble_frontier_candidates(
        self, obs: WorldObservation, limit: int = 5
    ) -> List[Tuple[float, int, Coord, List[Coord]]]:
        """Return the top nearby safe unknown frontiers, bounded by remaining energy."""
        start = obs.position
        max_steps = max(0, int(math.floor(obs.energy - 1.0)))
        if max_steps < 1:
            return []
        cells = self.beliefs.cells
        queue = deque([start])
        paths: Dict[Coord, List[Coord]] = {start: [start]}
        candidates: Dict[Coord, List[Coord]] = {}
        dirs = self.navigator.DIRS
        while queue and len(paths) <= self.budget.max_nodes_expanded_per_tick:
            current = queue.popleft()
            path = paths[current]
            distance = len(path) - 1
            if distance >= max_steps:
                continue
            for dx, dy in dirs:
                nxt = (current[0] + dx, current[1] + dy)
                if nxt in paths or self.anti_stuck.is_blacklisted(nxt, obs.step):
                    continue
                cell = cells.get(nxt)
                if cell is None:
                    if any(
                        (known := cells.get((nxt[0] + ax, nxt[1] + ay))) is not None
                        and (known.tile_type == TileType.HAZARD.value or known.overlay == "fire")
                        for ax, ay in dirs
                    ):
                        continue
                    candidates[nxt] = path + [nxt]
                    continue
                if (
                    cell.tile_type in (TileType.WALL.value, TileType.PIT.value, TileType.HAZARD.value)
                    or cell.overlay == "fire"
                    or (cell.tile_type == TileType.DOOR.value and not obs.has_key)
                    or (cell.tile_type == TileType.GATE.value and not cell.gate_open)
                ):
                    continue
                paths[nxt] = path + [nxt]
                queue.append(nxt)

        ranked = []
        for frontier, path in candidates.items():
            x, y = frontier
            revealed = sum(
                1 for dx in range(-2, 3) for dy in range(-2, 3)
                if (x + dx, y + dy) not in cells
            )
            path_len = len(path) - 1
            score = float(1 + revealed) / float(path_len + 1)
            ranked.append((score, path_len, frontier, path))
        # Select from the five nearest first, then maximize information per move.
        nearest = sorted(ranked, key=lambda item: (item[1], item[2]))[:limit]
        return sorted(nearest, key=lambda item: (-item[0], item[1], item[2]))

    def _dignity_triggered(self, obs: WorldObservation) -> bool:
        """Enter DIGNITY only at the specified low-energy/no-progress conditions."""
        if obs.energy <= 5.0:
            return True
        if obs.energy > 10.0:
            return False
        caches_discovered = len(self.beliefs.special_coords[TileType.CACHE.value])
        if caches_discovered >= 5:
            return True
        return not bool(self._gamble_frontier_candidates(obs, limit=1))

    def _dignity_action(
        self, obs: WorldObservation
    ) -> Tuple[str, Optional[Coord], str, bool]:
        """Choose one final meaningful objective, bypassing RVK reserve and goal lock."""
        keys = sorted(self.beliefs.special_coords[TileType.KEY.value])
        goals = sorted(self.beliefs.special_coords[TileType.GOAL.value])
        doors = sorted(
            coord for coord, cell in self.beliefs.cells.items()
            if cell.tile_type == TileType.DOOR.value
        )

        def nearest(candidates: List[Coord], has_key: bool) -> Optional[Coord]:
            ranked = []
            for coord in candidates:
                distance = self.navigator.safe_distance(
                    obs.position, coord, self.beliefs, has_key=has_key
                )
                if distance is not None:
                    ranked.append((distance, coord))
            if ranked:
                return min(ranked)[1]
            return min(candidates, key=lambda c: (
                abs(c[0] - obs.position[0]) + abs(c[1] - obs.position[1]), c
            )) if candidates else None

        known_key = nearest(keys, False)
        known_door = nearest(doors, True)
        known_goal = nearest(goals, True)

        # Final WIN is attempted only when the complete known sequence is
        # within the explicitly allowed two-step shortfall.
        if known_key is not None and known_door is not None and known_goal is not None:
            if obs.has_key:
                door_distance = self.navigator.safe_distance(
                    obs.position, known_door, self.beliefs, has_key=True
                )
                goal_distance = self.navigator.safe_distance(
                    known_door, known_goal, self.beliefs, has_key=True
                )
                total = (
                    door_distance + goal_distance
                    if door_distance is not None and goal_distance is not None else None
                )
                final_target = (
                    known_goal if obs.position == known_door
                    or obs.last_action_event.lower() in ("door_opened", "opened_door")
                    else known_door
                )
                final_kind = "goal" if final_target == known_goal else "door"
            else:
                key_distance = self.navigator.safe_distance(
                    obs.position, known_key, self.beliefs, has_key=False
                )
                door_distance = self.navigator.safe_distance(
                    known_key, known_door, self.beliefs, has_key=True
                )
                goal_distance = self.navigator.safe_distance(
                    known_door, known_goal, self.beliefs, has_key=True
                )
                total = (
                    key_distance + door_distance + goal_distance
                    if key_distance is not None
                    and door_distance is not None
                    and goal_distance is not None else None
                )
                final_target, final_kind = known_key, "key"
            if total is not None and obs.energy >= float(total) - 2.0:
                return final_kind, final_target, "final_win_attempt", True

        if not obs.has_key and known_key is not None:
            return "key", known_key, "dignity_toward_key", False
        if obs.has_key and known_door is not None and obs.position != known_door:
            if obs.last_action_event.lower() not in ("door_opened", "opened_door"):
                return "door", known_door, "dignity_toward_door", False
        if obs.has_key and known_goal is not None:
            return "goal", known_goal, "dignity_toward_goal", False

        # No known task object remains: prefer a reachable frontier; otherwise
        # take the safest legal non-hazard neighbor with the most unknown context.
        frontiers = self._gamble_frontier_candidates(obs, limit=1)
        if frontiers:
            return "frontier", frontiers[0][2], "dignity_last_step", False
        legal = self._legal_nonhazard_neighbors(obs.position, obs.has_key, obs.step)
        if not legal:
            # Never violate the Safety Gate merely to force movement.
            return "frontier", None, "dignity_no_safe_move", False
        def information_gain(coord: Coord) -> int:
            x, y = coord
            return sum(
                1 for dx, dy in self.navigator.DIRS
                if self.beliefs.get((x + dx, y + dy)) is None
            )
        target = sorted(legal, key=lambda c: (-information_gain(c), c))[0]
        return "frontier", target, "dignity_last_step", False

    def _rvk_metrics(self, obs: WorldObservation) -> Tuple[float, float, List[Tuple[int, Coord]]]:
        """Compute strategy reserve: hard reserve for a reachable cache, soft otherwise."""
        caches = []
        cache_targets = set(self.beliefs.special_coords[TileType.CACHE.value])
        for claim in self.beliefs.get_trusted_claims(min_trust=0.45, current_step=obs.step):
            if claim.claimed_kind == "cache":
                cache_targets.add(claim.coord)
        for cache in cache_targets:
            distance = self.navigator.safe_distance(
                obs.position, cache, self.beliefs, has_key=obs.has_key,
                max_cost=max(0.0, obs.energy - 1.0),
            )
            if distance is not None and distance <= obs.energy - 1.0:
                caches.append((distance, cache))
        caches.sort(key=lambda item: (item[0], item[1]))
        nearest_cache = caches[0][0] if caches else None
        # HARD_RESERVE preserves a route to a known feasible cache. Without one,
        # EXPLORE uses SOFT_RESERVE=5; GAMBLE can lower this to one at selection.
        reserve = float(nearest_cache + 5) if nearest_cache is not None else 5.0
        # Keep the soft exploration budget distinct from the one-unit GAMBLE
        # arrival buffer; only frontier feasibility in GAMBLE uses E-1.
        self._resource_reserve = 1.0 if self._gamble_active and nearest_cache is None else reserve
        self._safe_dist_to_nearest_cache = nearest_cache
        self._cache_feasible = bool(caches)
        return reserve, max(0.0, obs.energy - reserve), caches

    def _rvk_target_feasible(self, obs: WorldObservation, kind: str, target: Coord,
                             available: float) -> Tuple[bool, Optional[int]]:
        distance = self.navigator.safe_distance(
            obs.position, target, self.beliefs, has_key=obs.has_key,
            max_cost=max(0.0, obs.energy),
        )
        if kind == "cache":
            # A cache is a recovery destination; keep one energy unit for arrival.
            return distance is not None and distance <= obs.energy - 1.0, distance
        if kind == "frontier" and self._gamble_active:
            return distance is not None and distance <= obs.energy - 1.0, distance
        return distance is not None and distance <= available, distance

    def _rvk_select_subgoal(self, obs: WorldObservation) -> Tuple[str, Optional[Coord]]:
        reserve, available, caches = self._rvk_metrics(obs)
        special = self.beliefs.special_coords
        goals_set = set(special[TileType.GOAL.value])
        keys_set = set(special[TileType.KEY.value]) if not obs.has_key else set()
        for claim in self.beliefs.get_trusted_claims(min_trust=0.45, current_step=obs.step):
            if claim.claimed_kind == "goal":
                goals_set.add(claim.coord)
            elif claim.claimed_kind == "key" and not obs.has_key:
                keys_set.add(claim.coord)
        goals = sorted(goals_set)
        keys = sorted(keys_set)
        doors = sorted(c for c, cell in self.beliefs.cells.items()
                       if cell.tile_type == TileType.DOOR.value)
        self._safe_dist_to_goal = None
        self._win_feasible = False

        if obs.has_key and goals:
            distances = [self.navigator.safe_distance(obs.position, g, self.beliefs, has_key=True,
                         max_cost=max(0.0, available)) for g in goals]
            valid = [(d, g) for d, g in zip(distances, goals) if d is not None and d <= available]
            if valid:
                d, target = min(valid, key=lambda item: (item[0], item[1]))
                self._safe_dist_to_goal = d
                self._win_feasible = True
                self._resource_strategy = "WIN"
                if self._gamble_active:
                    self._gamble_active = False
                    self._gamble_burst_remaining = 0
                    self._gamble_exit_reason = "gamble_exit_win"
                return "goal", target

        if not obs.has_key and keys and doors and goals:
            sequences = []
            for key in keys:
                d1 = self.navigator.safe_distance(obs.position, key, self.beliefs, has_key=False,
                         max_cost=max(0.0, available))
                if d1 is None: continue
                for door in doors:
                    d2 = self.navigator.safe_distance(key, door, self.beliefs, has_key=True,
                             max_cost=max(0.0, available - d1))
                    if d2 is None: continue
                    for goal in goals:
                        d3 = self.navigator.safe_distance(door, goal, self.beliefs, has_key=True,
                                 max_cost=max(0.0, available - d1 - d2))
                        total = d1 + d2 + d3 if d3 is not None else float("inf")
                        if total <= available:
                            sequences.append((total, key, d1))
            if sequences:
                _, target, d1 = min(sequences, key=lambda item: (item[0], item[1]))
                self._safe_dist_to_goal = d1
                self._win_feasible = True
                self._resource_strategy = "WIN_SEQUENCE"
                if self._gamble_active:
                    self._gamble_active = False
                    self._gamble_burst_remaining = 0
                    self._gamble_exit_reason = "gamble_exit_win"
                return "key", target

        if caches:
            distance, target = caches[0]
            self._resource_strategy = "SURVIVE_CACHE"
            if self._gamble_active:
                self._gamble_active = False
                self._gamble_burst_remaining = 0
                self._gamble_exit_reason = "gamble_exit_cache"
            return "cache", target

        # If a key is known but the complete key-door-goal chain is not yet
        # evidenced, acquire it only when the current resource budget permits.
        if not obs.has_key and keys:
            feasible_keys = []
            for key in keys:
                distance = self.navigator.safe_distance(
                    obs.position, key, self.beliefs, has_key=False,
                    max_cost=max(0.0, available),
                )
                if distance is not None and distance <= available:
                    feasible_keys.append((distance, key))
            if feasible_keys:
                _, target = min(feasible_keys, key=lambda item: (item[0], item[1]))
                self._resource_strategy = "EXPLORE"
                return "key", target

        # GAMBLE is activated by the stated conditions, not only after the
        # five-unit exploration budget has already rejected the nearest frontier.
        gamble_candidates = self._gamble_frontier_candidates(obs, limit=5)
        caches_discovered = len(self.beliefs.special_coords[TileType.CACHE.value])
        if (
            not caches
            and obs.energy < 30.0
            and caches_discovered < 6
            and gamble_candidates
        ):
            score, _, target, _ = gamble_candidates[0]
            was_gambling = self._gamble_active
            self._gamble_active = True
            # Reaching a nearby frontier may require a new cell target, but it
            # must not restart the three-move burst. Restart only after the
            # burst is spent or a blocked path forces a fresh seed.
            if (
                not was_gambling
                or self._gamble_burst_remaining <= 0
                or self._gamble_exit_reason == "gamble_exit_blocked"
            ):
                self._gamble_burst_remaining = 3
            self._gamble_frontier_score = score
            self._resource_reserve = 1.0
            self._safe_dist_to_nearest_cache = None
            self._resource_strategy = "GAMBLE"
            return "frontier", target

        objective = None
        if not obs.has_key and keys:
            objective = min(keys, key=lambda c: abs(c[0]-obs.position[0]) + abs(c[1]-obs.position[1]))
        elif goals:
            objective = min(goals, key=lambda c: abs(c[0]-obs.position[0]) + abs(c[1]-obs.position[1]))
        frontier = self.navigator.find_frontier_bfs(
            start=obs.position, belief_store=self.beliefs, has_key=obs.has_key,
            anti_stuck=self.anti_stuck, step=obs.step, block_hazards=True,
        )
        if frontier.path is not None and len(frontier.path) >= 2:
            target = frontier.path[-1]
            feasible, distance = self._rvk_target_feasible(obs, "frontier", target, available)
            progresses = objective is None or (
                abs(target[0]-objective[0]) + abs(target[1]-objective[1])
                < abs(obs.position[0]-objective[0]) + abs(obs.position[1]-objective[1])
            )
            if feasible and progresses:
                self._resource_strategy = "EXPLORE" if obs.energy > 10.0 else "EMERGENCY"
                self._gamble_active = False
                self._gamble_burst_remaining = 0
                return "frontier", target
            self._infeasible_rejections_count += 1

        if self._gamble_active:
            self._gamble_active = False
            self._gamble_burst_remaining = 0
            self._gamble_exit_reason = "gamble_exit_exhausted"
        self._resource_strategy = "GRACEFUL_FAIL" if caches_discovered >= 6 else ("EMERGENCY" if obs.energy <= 10.0 else "EXPLORE")
        return "frontier", None

    def _update_active_goal(self, obs: WorldObservation, belief_stats: Dict[str, int]) -> Tuple[str, Optional[Coord]]:
        self._dignity_active = False
        self._dignity_reason = None
        self._dignity_final_win_attempt = False
        if self._dignity_triggered(obs):
            kind, target, reason, final_win = self._dignity_action(obs)
            self._dignity_active = True
            self._dignity_reason = reason
            self._dignity_final_win_attempt = final_win
            self._resource_strategy = "DIGNITY"
            self._gamble_active = False
            self._gamble_burst_remaining = 0
            self._goal_thrash_lock_active = False
            self._switch_rejected_reason = None
            if target is None:
                return kind, None
            if (
                self._active_goal is None
                or self._active_goal.kind != kind
                or self._active_goal.cell != target
            ):
                self._commit_active_goal(kind, target, obs.step, invalidated=True)
            self._active_destination = target
            self._active_subgoal = kind
            self._last_viability_check_step = obs.step
            return kind, target

        current = self._active_goal
        if current is not None and obs.step - self._last_viability_check_step >= 5:
            self._last_viability_check_step = obs.step
            reserve, available, _ = self._rvk_metrics(obs)
            viable, distance = self._rvk_target_feasible(obs, current.kind, current.cell, available)
            self._safe_dist_to_goal = distance
            if not viable:
                self._goal_invalidated_pending = True
                self._viability_lost_reason = "viability_lost"
        invalidated = self._goal_invalidated_pending or self._goal_is_invalid(obs)
        reached = current is not None and current.cell == obs.position
        if self._gamble_active and invalidated and not reached:
            self._gamble_exit_reason = "gamble_exit_blocked"
        event_name = obs.last_action_event.lower()
        world_event = event_name in (
            "picked_key", "key_picked", "door_opened", "opened_door",
            "goal_reached",
        )
        goal_visible = bool(belief_stats.get("new_goal_observed", 0))
        wall_shift = int(belief_stats.get("existing_map_changes", 0)) > 0
        emergency = (
            obs.energy < 25.0
            and bool(self.beliefs.special_coords[TileType.CACHE.value])
            and (current is None or current.kind != "cache")
        )
        gamble_reselect = self._gamble_active and self._gamble_burst_remaining <= 0
        cache_visible = bool(belief_stats.get("new_cache_observed", 0))
        gamble_activation_event = False
        if not self._gamble_active and obs.energy < 30.0 and len(self.beliefs.special_coords[TileType.CACHE.value]) < 6:
            _, _, feasible_caches = self._rvk_metrics(obs)
            gamble_activation_event = not feasible_caches and bool(
                self._gamble_frontier_candidates(obs, limit=5)
            )
        if self._gamble_active and current is not None:
            # During the three-move burst, ordinary map discoveries do not
            # reselect the seed. A blocked route is detected by safe_distance below.
            selection_event = (
                reached or invalidated or world_event or goal_visible
                or cache_visible or gamble_reselect
            )
        else:
            selection_event = current is None or reached or invalidated or world_event or goal_visible or wall_shift or emergency or cache_visible or gamble_reselect or gamble_activation_event
        self._goal_thrash_lock_active = obs.step < self._goal_lock_until
        if not selection_event:
            if self._gamble_active and current is not None and current.kind == "frontier":
                distance = self.navigator.safe_distance(
                    obs.position, current.cell, self.beliefs, has_key=obs.has_key,
                    max_cost=max(0.0, obs.energy - 1.0),
                )
                if distance is None:
                    self._goal_invalidated_pending = True
                    self._gamble_exit_reason = "gamble_exit_blocked"
                    selection_event = True
                else:
                    self._active_destination = current.cell
                    self._active_subgoal = current.kind
                    return current.kind, current.cell
            if not selection_event and current is None:
                return "frontier", None
            if not selection_event:
                self._active_destination = current.cell
                self._active_subgoal = current.kind
                return current.kind, current.cell

        candidate_kind, candidate_cell = self._rvk_select_subgoal(obs)
        if candidate_kind == "frontier" and candidate_cell is None:
            frontier = self.navigator.find_frontier_bfs(
                start=obs.position, belief_store=self.beliefs, has_key=obs.has_key,
                anti_stuck=self.anti_stuck, step=obs.step, block_hazards=True,
            )
            if frontier.path is not None and len(frontier.path) >= 2:
                candidate_cell = frontier.path[-1]

        if candidate_cell is None:
            if invalidated or reached:
                self._active_goal = None
                self._active_destination = None
                self._active_subgoal = None
                self._goal_invalidated_pending = False
                self.navigator.cached_path = None
                return candidate_kind, None
            if current is not None:
                return current.kind, current.cell
            return candidate_kind, None

        reserve, available, _ = self._rvk_metrics(obs)
        feasible, safe_distance = self._rvk_target_feasible(obs, candidate_kind, candidate_cell, available)
        if not feasible:
            self._infeasible_rejections_count += 1
            self._switch_rejected_reason = "infeasible_" + candidate_kind
            if current is not None and not invalidated:
                return current.kind, current.cell
            self._active_goal = None
            self._active_destination = None
            self._active_subgoal = None
            return "frontier", None
        if candidate_kind in ("goal", "trusted_claim_goal"):
            self._safe_dist_to_goal = safe_distance
        candidate_priority = self._goal_priority(candidate_kind)
        candidate_cost = safe_distance if safe_distance is not None else float("inf")
        current_cost = (
            abs(obs.position[0] - current.cell[0]) + abs(obs.position[1] - current.cell[1])
            if current is not None else float("inf")
        )
        emergency_switch = (
            (emergency and candidate_kind == "cache")
            or self._viability_lost_reason == "viability_lost"
            or self._gamble_active
        )
        replace = current is None or invalidated or reached or emergency_switch
        if current is not None and not replace:
            replace = (
                candidate_priority > current.priority
                or (candidate_priority == current.priority and candidate_cell != current.cell
                    and candidate_cost <= current_cost - 4)
            )
        if self._goal_thrash_lock_active and not emergency_switch and not invalidated and current is not None:
            replace = False
            self._switch_rejected_reason = "goal_thrash_lock"
        elif not replace and current is not None and (candidate_kind, candidate_cell) != (current.kind, current.cell):
            self._switch_rejected_reason = "hysteresis_insufficient_priority_or_cost_gain"

        if replace:
            self._commit_active_goal(candidate_kind, candidate_cell, obs.step, invalidated=invalidated)
            self._last_viability_check_step = obs.step
        active = self._active_goal
        if active is None:
            return candidate_kind, candidate_cell
        self._active_destination = active.cell
        self._active_subgoal = active.kind
        return active.kind, active.cell

    def _safe_neighbors(self, pos: Coord, has_key: bool, step: int) -> List[Coord]:
        out: List[Coord] = []
        px, py = pos
        for dx, dy in ((0, -1), (0, 1), (1, 0), (-1, 0)):
            nxt = (px + dx, py + dy)
            if self.beliefs.is_passable(nxt, has_key=has_key) and not self.anti_stuck.is_blacklisted(nxt, step):
                out.append(nxt)
        return out

    def _register_visible_hazards(self, obs: WorldObservation) -> None:
        """Persist directly observed hazards before planning; impact feedback survives fog."""
        observed = [
            (cell.x, cell.y, float(cell.hazard_damage or 0.0))
            for cell in obs.visible_cells
            if cell.tile_type == TileType.HAZARD.value
        ]
        if obs.last_damage > 0.0 and obs.last_action_event == "hazard":
            observed.append((obs.position[0], obs.position[1], float(obs.last_damage)))

        for coord_x, coord_y, damage in observed:
            coord = (coord_x, coord_y)
            self.known_hazard_cells.add(coord)
            cell = self.beliefs.get(coord)
            if cell is None:
                self.beliefs.map_version += 1
                cell = BeliefCell(
                    coord=coord,
                    tile_type=TileType.HAZARD.value,
                    first_seen_step=obs.step,
                    last_seen_step=obs.step,
                    observed_damage=damage,
                )
                self.beliefs.cells[coord] = cell
                self.beliefs._update_special_index(coord, None, TileType.HAZARD.value)
            else:
                old_type = cell.tile_type
                if old_type != TileType.HAZARD.value:
                    self.beliefs.map_version += 1
                cell.tile_type = TileType.HAZARD.value
                cell.last_seen_step = obs.step
                cell.confidence = 1.0
                cell.source_type = "direct"
                cell.observed_damage = max(cell.observed_damage, damage)
                self.beliefs._update_special_index(coord, old_type, TileType.HAZARD.value)

    def _is_known_hazard(self, coord: Coord) -> bool:
        cell = self.beliefs.get(coord)
        return coord in self.known_hazard_cells or (
            cell is not None and cell.tile_type == TileType.HAZARD.value
        )

    def _legal_nonhazard_neighbors(self, pos: Coord, has_key: bool, step: int) -> List[Coord]:
        px, py = pos
        out: List[Coord] = []
        for dx, dy in ((0, -1), (0, 1), (1, 0), (-1, 0)):
            nxt = (px + dx, py + dy)
            if (
                self.beliefs.is_passable(nxt, has_key=has_key)
                and not self._is_known_hazard(nxt)
                and not self.anti_stuck.is_blacklisted(nxt, step)
            ):
                out.append(nxt)
        return out

    def safety_blocked(self, cell: Coord, has_key: bool, energy: float) -> bool:
        """Single invariant used at the final action boundary: known hazards are blocked."""
        del has_key, energy  # retained in the contract for future terrain/energy policies
        return self._is_known_hazard(cell)

    def _safety_guard_action(
        self, action: ActionType, target: Optional[Coord], intent_reason: str,
        algorithm: str, obs: WorldObservation,
        final_destination: Optional[Coord] = None,
    ) -> Tuple[ActionType, Optional[Coord], str, str, Coord]:
        self._last_safe_astar_redirected = False
        self._last_local_astar_nodes = 0
        self._last_oscillation_blacklist_used = False
        dx, dy = ACTION_DELTAS[action]
        chosen = (obs.position[0] + dx, obs.position[1] + dy)
        if action in (ActionType.WAIT, ActionType.INTERACT):
            return action, target, intent_reason, algorithm, chosen

        known_hazard = self.safety_blocked(chosen, obs.has_key, obs.energy)
        unknown_adjacent_hazard = (
            self.beliefs.get(chosen) is None
            and any(self._is_known_hazard((chosen[0] + ax, chosen[1] + ay))
                    for ax, ay in ((0, -1), (0, 1), (1, 0), (-1, 0)))
        )
        if not known_hazard and not unknown_adjacent_hazard:
            return action, target, intent_reason, algorithm, chosen

        self._safety_blocked_hits += 1
        destination = final_destination or self._active_destination
        safe_astar_nodes = 0
        if destination is not None and destination != obs.position:
            # Block every known hazard and every unknown cell immediately adjacent
            # to one. This is stricter than assigning a large traversal cost.
            blocked_cells: Set[Coord] = set()
            for hx, hy in self.known_hazard_cells:
                for ax, ay in ((0, -1), (0, 1), (1, 0), (-1, 0)):
                    neighbor = (hx + ax, hy + ay)
                    if self.beliefs.get(neighbor) is None:
                        blocked_cells.add(neighbor)
            if self._last_tick_was_safety_redirect and len(self._position_history) >= 3:
                two_ticks_ago = self._position_history[0]
                if two_ticks_ago != obs.position:
                    blocked_cells.add(two_ticks_ago)
                    self.anti_stuck.blacklist[two_ticks_ago] = max(
                        self.anti_stuck.blacklist.get(two_ticks_ago, 0), obs.step + 2
                    )
                    self._oscillation_blacklist_hits += 1
                    self._last_oscillation_blacklist_used = True

            local_result = self.navigator.plan(
                start=obs.position,
                goal=destination,
                belief_store=self.beliefs,
                step=obs.step,
                has_key=obs.has_key,
                hazard_cost=self.prediction.learned_hazard_cost,
                crack_cost=self.prediction.learned_crack_cost,
                hazard_multiplier=1.0,
                anti_stuck=self.anti_stuck,
                force_replan=True,
                block_hazards=True,
                blocked_cells=blocked_cells,
            )
            safe_astar_nodes = local_result.nodes_expanded
            self._last_local_astar_nodes = safe_astar_nodes
            if (
                local_result.path is not None
                and len(local_result.path) >= 2
                and local_result.path[-1] == destination
            ):
                next_safe = local_result.path[1]
                next_is_unknown_near_hazard = (
                    self.beliefs.get(next_safe) is None
                    and any(self._is_known_hazard((next_safe[0] + ax, next_safe[1] + ay))
                            for ax, ay in ((0, -1), (0, 1), (1, 0), (-1, 0)))
                )
                if (
                    not self._is_known_hazard(next_safe)
                    and not next_is_unknown_near_hazard
                    and not (self._last_tick_was_safety_redirect
                             and len(self._position_history) >= 3
                             and next_safe == self._position_history[0])
                ):
                    safe_action = DELTA_TO_ACTION[(next_safe[0] - obs.position[0], next_safe[1] - obs.position[1])]
                    self._last_safe_astar_redirected = True
                    self._last_tick_was_safety_redirect = True
                    return safe_action, next_safe, intent_reason + ":safe_astar_redirect", algorithm + "_SAFE_ASTAR", next_safe

        # If route-level safe replanning cannot preserve destination progress,
        # do not choose an arbitrary neighbor. Only the audited exception may cross.
        alternatives = self._legal_nonhazard_neighbors(obs.position, obs.has_key, obs.step)
        alternatives = [
            p for p in alternatives
            if not (
                self.beliefs.get(p) is None
                and any(self._is_known_hazard((p[0] + ax, p[1] + ay))
                        for ax, ay in ((0, -1), (0, 1), (1, 0), (-1, 0)))
            )
        ]

        # Auditable exception: all non-hazard alternatives are exhausted, crossing
        # makes strict progress toward the selected objective, and energy remains
        # above the hazard cost plus a fixed safety reserve after the crossing.
        hazard_cell = self.beliefs.get(chosen)
        hazard_cost = max(
            self.prediction.learned_hazard_cost,
            hazard_cell.observed_damage if hazard_cell is not None else 0.0,
        )
        projected_energy = obs.energy - 1.0 - hazard_cost
        objective_reason = intent_reason.lower()
        objective_is_goal_key_or_door = (
            any(token in objective_reason for token in ("goal", "key", "door"))
            or (obs.active_goal is not None and destination == obs.active_goal)
        )
        strictly_closer = bool(
            destination is not None
            and abs(chosen[0] - destination[0]) + abs(chosen[1] - destination[1])
            < abs(obs.position[0] - destination[0]) + abs(obs.position[1] - destination[1])
        )
        if (
            known_hazard
            and not alternatives
            and objective_is_goal_key_or_door
            and projected_energy >= hazard_cost + 20.0
            and strictly_closer
        ):
            return action, target, "forced_hazard_crossing", algorithm + "_AUDITED_ESCAPE", chosen

        return ActionType.WAIT, obs.position, "safety_hold_no_safe_escape", algorithm + "_SAFETY_HOLD", obs.position

    def _build_command(
        self,
        action: ActionType,
        target: Optional[Coord],
        intent_reason: str,
        is_escaping: bool,
        algorithm: str,
        nodes_expanded: int,
        subgoal: str,
        info_loss: bool,
        t0: float,
        obs: WorldObservation,
    ) -> NPCCommand:
        action, target, intent_reason, algorithm, expected_pos = self._safety_guard_action(
            action, target, intent_reason, algorithm, obs,
            final_destination=self._active_destination,
        )
        self._anti_freeze_triggered = False
        if action == ActionType.WAIT:
            legal = [
                cell for cell in self._legal_nonhazard_neighbors(obs.position, obs.has_key, obs.step)
                if not (
                    self.beliefs.get(cell) is None
                    and any(self._is_known_hazard((cell[0] + ax, cell[1] + ay))
                            for ax, ay in ((0, -1), (0, 1), (1, 0), (-1, 0)))
                )
            ]
            if legal:
                frontier = self.navigator.find_frontier_bfs(
                    start=obs.position, belief_store=self.beliefs, has_key=obs.has_key,
                    anti_stuck=self.anti_stuck, step=obs.step, block_hazards=True,
                )
                next_pos = frontier.path[1] if frontier.path and len(frontier.path) >= 2 and frontier.path[1] in legal else sorted(legal)[0]
                if self._dignity_active and self._active_destination is not None:
                    dignity_routes = []
                    for neighbor in legal:
                        distance = self.navigator.safe_distance(
                            neighbor, self._active_destination, self.beliefs,
                            has_key=obs.has_key,
                        )
                        if distance is not None:
                            dignity_routes.append((distance, neighbor))
                    if dignity_routes:
                        next_pos = min(dignity_routes)[1]
                action = DELTA_TO_ACTION[(next_pos[0] - obs.position[0], next_pos[1] - obs.position[1])]
                target = next_pos
                expected_pos = next_pos
                intent_reason = (
                    self._dignity_reason or "dignity_last_step"
                    if self._dignity_active else "anti_freeze_forced_move"
                )
                algorithm = algorithm + ("_DIGNITY" if self._dignity_active else "_ANTI_FREEZE")
                self._anti_freeze_triggered = True
        if action == ActionType.WAIT:
            self._consecutive_wait_count += 1
        else:
            self._consecutive_wait_count = 0
        if self._gamble_active and action not in (ActionType.WAIT, ActionType.INTERACT):
            self._gamble_burst_remaining = max(0, self._gamble_burst_remaining - 1)
        self._last_tick_was_safety_redirect = "safety_redirect" in intent_reason
        dx, dy = ACTION_DELTAS[action]
        expected_cell = self.beliefs.get(expected_pos)
        expected_dmg = expected_cell.observed_damage if expected_cell else 0.0
        used_source = expected_cell.sign_source if expected_cell else None

        self.prediction.record_prediction(
            step=obs.step,
            action=action,
            current_pos=obs.position,
            expected_pos=expected_pos,
            expected_passable=self.beliefs.is_passable(expected_pos, has_key=obs.has_key),
            expected_damage=expected_dmg,
            used_source=used_source,
            expected_confidence=self.homeostasis.state.confidence,
        )
        self.last_target = expected_pos

        dt_ms = (time.perf_counter() - t0) * 1000.0
        self.last_tick_time_ms = dt_ms
        self.tick_times_ms.append(dt_ms)
        self.total_ticks += 1

        cmd = NPCCommand(
            action=action,
            target=target,
            intent_reason=intent_reason,
            confidence=round(self.homeostasis.state.confidence, 4),
            stress=round(self.homeostasis.state.stress, 4),
            is_escaping_stuck=is_escaping,
            algorithm_used=algorithm,
            nodes_expanded=nodes_expanded,
            tick_time_ms=round(dt_ms, 4),
            subgoal=subgoal,
            info_loss=info_loss,
        )

        if self.decision_log_path is not None:
            with self.decision_log_path.open("a", encoding="utf-8") as f:
                f.write(
                    json.dumps(
                        {
                            "step": obs.step,
                            "pos": list(obs.position),
                            "action": cmd.action.value,
                            "target": list(cmd.target) if cmd.target else None,
                            "intent_reason": cmd.intent_reason,
                            "confidence": cmd.confidence,
                            "stress": cmd.stress,
                            "is_escaping_stuck": cmd.is_escaping_stuck,
                            "algorithm_used": cmd.algorithm_used,
                            "nodes_expanded": cmd.nodes_expanded,
                            "tick_time_ms": cmd.tick_time_ms,
                            "subgoal": cmd.subgoal,
                            "energy": obs.energy,
                            "has_key": obs.has_key,
                            "known_hazards": [list(coord) for coord in sorted(self.known_hazard_cells)],
                            "visible_hazards": sum(1 for c in obs.visible_cells if c.tile_type == TileType.HAZARD.value),
                            "action_source": cmd.algorithm_used,
                            "chosen_cell_is_hazard": self._is_known_hazard(expected_pos),
                            "chosen_cell_cost": (self.prediction.learned_hazard_cost if self._is_known_hazard(expected_pos) else 1.0),
                            "fallback_used": ("ESCAPE" in cmd.algorithm_used or "SAFETY" in cmd.algorithm_used),
                            "event": obs.last_action_event,
                            "safety_blocked_hits": self._safety_blocked_hits,
                            "final_destination": list(self._active_destination) if self._active_destination else None,
                            "redirected_by_safe_astar": self._last_safe_astar_redirected,
                            "local_astar_nodes": self._last_local_astar_nodes,
                            "oscillation_blacklist_hits": self._oscillation_blacklist_hits,
                            "reason": "anti_oscillation_blacklist" if self._last_oscillation_blacklist_used else cmd.intent_reason,
                            "active_goal_kind": self._active_goal.kind if self._active_goal else None,
                            "active_goal_cell": list(self._active_goal.cell) if self._active_goal else None,
                            "goal_changed_this_tick": self._goal_changed_this_tick,
                            "switch_rejected_reason": self._switch_rejected_reason,
                            "thrash_lock_active": self._goal_thrash_lock_active,
                            "map_version": self.beliefs.map_version,
                            "plan_reused": self._last_plan_reused,
                            "plan_len": self._last_plan_len,
                            "deaths_reason": "energy_depleted" if obs.energy <= 0.0 else None,
                            "strategy": self._resource_strategy,
                            "safe_dist_to_goal": self._safe_dist_to_goal,
                            "safe_dist_to_nearest_cache": self._safe_dist_to_nearest_cache,
                            "reserve": self._resource_reserve,
                            "win_feasible": self._win_feasible,
                            "cache_feasible": self._cache_feasible,
                            "viability_lost_reason": self._viability_lost_reason,
                            "infeasible_rejections_count": self._infeasible_rejections_count,
                            "mode": "TRAPPED" if cmd.action == ActionType.WAIT else ("GAMBLE" if self._gamble_active else self._resource_strategy),
                            "reserve_used": self._resource_reserve,
                            "gamble_burst_remaining": self._gamble_burst_remaining,
                            "caches_discovered": len(self.beliefs.special_coords[TileType.CACHE.value]),
                            "frontier_score_top": self._gamble_frontier_score,
                            "consecutive_wait_count": self._consecutive_wait_count,
                            "anti_freeze_triggered": self._anti_freeze_triggered,
                            "gamble_exit_reason": self._gamble_exit_reason,
                            "dignity_active": self._dignity_active,
                            "dignity_reason": self._dignity_reason,
                            "dignity_final_win_attempt": self._dignity_final_win_attempt,
                        }
                    )
                    + "\n"
                )

        if obs.active_goal is not None:
            self.tii.set_goal(
                str(obs.active_goal),
                {
                    "position": list(obs.position),
                    "energy": obs.energy,
                    "step": obs.step,
                    "scenario": obs.scenario_name,
                },
            )
        self.tii.observe(
            "npc-current-position",
            {
                "position": list(obs.position),
                "energy": obs.energy,
                "action": cmd.action.value,
                "intent_reason": cmd.intent_reason,
                "confidence": cmd.confidence,
            },
            source="world_observation",
            evidence_level="verified_fact" if obs.visible_cells else "source_reported",
            confidence=cmd.confidence,
            node_type="Observation",
            event_time=float(obs.step),
        )
        # AL-MIZAN audits the provenance and confidence of the observation
        # supporting this tick. It is deliberately non-blocking: game actions
        # remain governed by NPCBrain's deterministic safety/navigation logic.
        current_node = self.tii.knowledge_nodes.get("npc-current-position")
        current_evidence = (
            current_node.evidence[-1]
            if current_node is not None and current_node.evidence else None
        )
        verified_observation = bool(
            obs.visible_cells
            and current_evidence is not None
            and current_evidence.source == "world_observation"
            and current_evidence.evidence_level == "verified_fact"
        )
        evidence_items = []
        if current_evidence is not None:
            evidence_items.append(EvidenceItem(
                evidence_id="npc-observation-%s" % obs.step,
                source=current_evidence.source,
                quote=json.dumps({
                    "position": list(obs.position),
                    "visible_cell_count": len(obs.visible_cells),
                    "step": obs.step,
                    "action": cmd.action.value,
                }, sort_keys=True),
                confidence=current_evidence.confidence,
                verified=verified_observation,
            ))
        assessment = self.al_mizan_governance.assess(evidence_items)
        self._last_evidence_assessment = {
            "decision": assessment.decision.value,
            "reason": assessment.reason,
            "eligible_count": assessment.eligible_count,
            "rejected_count": assessment.rejected_count,
            "verified_observation": verified_observation,
        }
        self.tii.make_decision(
            goal=str(obs.active_goal) if obs.active_goal is not None else "maintain state",
            alternatives=[{"action": cmd.action.value}],
            chosen_option=cmd.action.value,
            reasons=[cmd.intent_reason, cmd.subgoal],
            constraints={"energy": obs.energy, "max_energy": obs.max_energy},
            risks={"evidence_governance": dict(self._last_evidence_assessment)},
            reversible=True,
        )

        return cmd

    def finalize_episode(self, scenario: str, success: bool, steps: int) -> None:
        self.self_model.record_episode(
            scenario=scenario,
            success=success,
            steps=steps,
            stuck_events=self.anti_stuck.stuck_events,
            escape_successes=self.anti_stuck.escape_successes,
            deceptions_detected=self.beliefs.evidence.deceptions_detected,
            deceptions_encountered=self.beliefs.evidence.deceptions_encountered,
            false_trust=self._episode_false_trust,
        )
        self.tii.observe(
            f"episode-{scenario}",
            {"success": success, "steps": steps},
            source="episode_result",
            evidence_level="verified_fact",
            confidence=1.0,
            node_type="Event",
            event_time=float(steps),
        )
        self.tii.consolidate()

    def memory_footprint_kb(self) -> float:
        pending_count = sum(len(v) for v in self.beliefs.evidence.pending_claims.values())
        cached_len = len(self.navigator.cached_path) if self.navigator.cached_path else 0
        total_bytes = (
            sys.getsizeof(self.beliefs.cells)
            + len(self.beliefs.cells) * 160
            + sys.getsizeof(self.beliefs.evidence.sources)
            + len(self.beliefs.evidence.sources) * 96
            + sys.getsizeof(self.beliefs.evidence.pending_claims)
            + pending_count * 72
            + sys.getsizeof(self.tick_times_ms)
            + len(self.tick_times_ms) * 8
            + sys.getsizeof(self.prediction.errors_history)
            + len(self.prediction.errors_history) * 128
            + sys.getsizeof(self.self_model.prediction_outcomes)
            + len(self.self_model.prediction_outcomes) * 56
            + sys.getsizeof(self.demoted_goals)
            + len(self.demoted_goals) * 48
            + sys.getsizeof(self.anti_stuck.blacklist)
            + len(self.anti_stuck.blacklist) * 48
            + sys.getsizeof(self.anti_stuck.history)
            + len(self.anti_stuck.history) * 32
            + cached_len * 32
        )
        return round(total_bytes / 1024.0, 3)

    def get_debug_snapshot(self) -> Dict[str, Any]:
        """Return a developer-friendly snapshot of the NPC's cognitive state."""
        with self._lock:
            trusted = [s.source_id for s in self.beliefs.evidence.sources.values() if s.trust_score >= 0.45]
            untrusted = [s.source_id for s in self.beliefs.evidence.sources.values() if s.trust_score < 0.25]
            return {
                "total_ticks": self.total_ticks,
                "belief_count": len(self.beliefs.cells),
                "pending_claims": sum(len(v) for v in self.beliefs.evidence.pending_claims.values()),
                "demoted_goals": [list(c) for c in sorted(self.demoted_goals)],
                "energy": round(self.homeostasis.state.energy, 3),
                "stress": round(self.homeostasis.state.stress, 4),
                "confidence": round(self.homeostasis.state.confidence, 4),
                "uncertainty": round(self.homeostasis.state.uncertainty, 4),
                "learned_hazard_cost": self.prediction.learned_hazard_cost,
                "learned_crack_cost": self.prediction.learned_crack_cost,
                "trusted_sources": sorted(trusted),
                "untrusted_sources": sorted(untrusted),
                "last_tick_time_ms": round(self.last_tick_time_ms, 4),
                "memory_footprint_kb": self.memory_footprint_kb(),
                "tii": self.tii.self_evaluate(),
                "evidence_governance": dict(self._last_evidence_assessment) if self._last_evidence_assessment else None,
            }

    def to_dict(self) -> Dict[str, Any]:
        """Serialize full cognitive state to a JSON-compatible dictionary."""
        with self._lock:
            return {
                "version": "1.5.1-rc.1",
                "state_version": 3,
                "ticks_per_game_day": self.tii.ticks_per_game_day,
                "seed": self.seed,
                "persist_trust": self.persist_trust,
                "thread_safe": self.thread_safe,
                "budget": {
                    "max_nodes_expanded_per_tick": self.budget.max_nodes_expanded_per_tick,
                    "max_belief_updates_per_tick": self.budget.max_belief_updates_per_tick,
                    "max_belief_size": self.budget.max_belief_size,
                    "re_plan_interval": self.budget.re_plan_interval,
                    "unbounded": self.budget.unbounded,
                    "max_tick_history": self.budget.max_tick_history,
                    "max_error_history": self.budget.max_error_history,
                    "max_prediction_outcomes": self.budget.max_prediction_outcomes,
                    "max_pending_claims": self.budget.max_pending_claims,
                    "claim_max_age_steps": self.budget.claim_max_age_steps,
                    "local_uncertainty_radius": self.budget.local_uncertainty_radius,
                },
                "homeostasis": {
                    "energy": self.homeostasis.state.energy,
                    "max_energy": self.homeostasis.state.max_energy,
                    "stress": self.homeostasis.state.stress,
                    "confidence": self.homeostasis.state.confidence,
                    "uncertainty": self.homeostasis.state.uncertainty,
                    "memory_pressure": self.homeostasis.state.memory_pressure,
                    "goal_progress": self.homeostasis.state.goal_progress,
                },
                "cells": [
                    {
                        "coord": [c[0], c[1]],
                        "tile_type": b.tile_type,
                        "overlay": b.overlay,
                        "sign_claim": {"kind": b.sign_claim.kind, "x": b.sign_claim.x, "y": b.sign_claim.y} if b.sign_claim else None,
                        "sign_source": b.sign_source,
                        "first_seen_step": b.first_seen_step,
                        "last_seen_step": b.last_seen_step,
                        "confidence": b.confidence,
                        "source_type": b.source_type,
                        "observed_damage": b.observed_damage,
                        "gate_open": b.gate_open,
                        "relay_active": b.relay_active,
                    }
                    for c, b in self.beliefs.cells.items()
                ],
                "sources": {
                    sid: {
                        "trust_score": st.trust_score,
                        "claims_made": st.claims_made,
                        "claims_supported": st.claims_supported,
                        "claims_contradicted": st.claims_contradicted,
                    }
                    for sid, st in self.beliefs.evidence.sources.items()
                },
                "pending_claims": [
                    {
                        "coord": [pc.coord[0], pc.coord[1]],
                        "claimed_kind": pc.claimed_kind,
                        "source_id": pc.source_id,
                        "step_received": pc.step_received,
                    }
                    for clist in self.beliefs.evidence.pending_claims.values()
                    for pc in clist
                ],
                "belief_store_runtime": {
                    "boundary_changed": self.beliefs.boundary_changed,
                    "contradictions_detected": self.beliefs.contradictions_detected,
                    "total_updates_applied": self.beliefs.total_updates_applied,
                    "total_updates_dropped_by_budget": self.beliefs.total_updates_dropped_by_budget,
                    "map_version": self.beliefs.map_version,
                    "evidence": {
                        "deceptions_detected": self.beliefs.evidence.deceptions_detected,
                        "deceptions_encountered": self.beliefs.evidence.deceptions_encountered,
                        "false_trust_events": self.beliefs.evidence.false_trust_events,
                        "stale_claims_expired": self.beliefs.evidence.stale_claims_expired,
                        "total_pending_count": self.beliefs.evidence._total_pending_count,
                    },
                },
                "prediction": {
                    "learned_hazard_cost": self.prediction.learned_hazard_cost,
                    "learned_crack_cost": self.prediction.learned_crack_cost,
                    "total_errors_recorded": self.prediction.total_errors_recorded,
                    "total_nonzero_errors": self.prediction.total_nonzero_errors,
                },
                "self_model": {
                    "total_prediction_count": self.self_model.total_prediction_count,
                    "total_prediction_correct": self.self_model.total_prediction_correct,
                    "total_brier_sum": self.self_model.total_brier_sum,
                    "stuck_events_count": self.self_model.stuck_events_count,
                    "escape_successes_count": self.self_model.escape_successes_count,
                    "deception_detected_count": self.self_model.deception_detected_count,
                    "deception_encountered_count": self.self_model.deception_encountered_count,
                    "false_trust_count": self.self_model.false_trust_count,
                    "scenarios": {
                        k: {
                            "episodes": v.episodes,
                            "successes": v.successes,
                            "total_steps_on_success": v.total_steps_on_success,
                        }
                        for k, v in self.self_model.scenarios.items()
                    },
                },
                "demoted_goals": [list(g) for g in self.demoted_goals],
                "last_energy": self.last_energy,
                "last_target": list(self.last_target) if self.last_target else None,
                "active_destination": list(self._active_destination) if self._active_destination else None,
                "active_subgoal": self._active_subgoal,
                "active_goal": ({"kind": self._active_goal.kind, "cell": list(self._active_goal.cell), "priority": self._active_goal.priority, "set_at_step": self._active_goal.set_at_step} if self._active_goal else None),
                "active_goal_expires_at": self._active_goal_expires_at,
                "goal_switch_count": self._goal_switch_count,
                "goal_switch_steps": list(self._goal_switch_steps),
                "goal_lock_until": self._goal_lock_until,
                "goal_invalidated_pending": self._goal_invalidated_pending,
                "position_history": [list(pos) for pos in self._position_history],
                "last_tick_was_safety_redirect": self._last_tick_was_safety_redirect,
                "gamble_active": self._gamble_active,
                "gamble_burst_remaining": self._gamble_burst_remaining,
                "gamble_frontier_score": self._gamble_frontier_score,
                "gamble_exit_reason": self._gamble_exit_reason,
                "consecutive_wait_count": self._consecutive_wait_count,
                "anti_freeze_triggered": self._anti_freeze_triggered,
                "total_ticks": self.total_ticks,
                # Runtime state required for exact checkpoint continuation.
                "rng_state": self.rng.getstate(),
                "anti_stuck": {
                    "stall_threshold": self.anti_stuck.stall_threshold,
                    "oscillation_window": self.anti_stuck.oscillation_window,
                    "history": [list(pos) for pos in self.anti_stuck.history],
                    "blocked_streak": self.anti_stuck.blocked_streak,
                    "path_fail_streak": self.anti_stuck.path_fail_streak,
                    "blacklist": [
                        {"coord": list(coord), "expires_at": expiry}
                        for coord, expiry in sorted(self.anti_stuck.blacklist.items())
                    ],
                    "stuck_events": self.anti_stuck.stuck_events,
                    "escape_attempts": self.anti_stuck.escape_attempts,
                    "escape_successes": self.anti_stuck.escape_successes,
                    "active_escape_start_pos": (
                        list(self.anti_stuck._active_escape_start_pos)
                        if self.anti_stuck._active_escape_start_pos is not None else None
                    ),
                    "active_escape_step": self.anti_stuck._active_escape_step,
                },
                "navigator": {
                    "cached_path": (
                        [list(pos) for pos in self.navigator.cached_path]
                        if self.navigator.cached_path is not None else None
                    ),
                    "cached_goal": (
                        list(self.navigator.cached_goal)
                        if self.navigator.cached_goal is not None else None
                    ),
                    "last_plan_step": self.navigator.last_plan_step,
                    "cached_map_version": self.navigator.cached_map_version,
                    "replans_per_episode": self.navigator.replans_per_episode,
                    "info_loss_decisions": self.navigator.info_loss_decisions,
                    "total_nodes_expanded": self.navigator.total_nodes_expanded,
                },
                "meta": {
                    "consecutive_astar_failures": self.meta.consecutive_astar_failures,
                    "total_interventions": self.meta.total_interventions,
                },
                "prediction_runtime": {
                    "pending": (
                        {
                            "step": self.prediction.pending.step,
                            "action": self.prediction.pending.action.value,
                            "current_pos": list(self.prediction.pending.current_pos),
                            "expected_pos": list(self.prediction.pending.expected_pos),
                            "expected_passable": self.prediction.pending.expected_passable,
                            "expected_damage": self.prediction.pending.expected_damage,
                            "used_source": self.prediction.pending.used_source,
                            "expected_confidence": self.prediction.pending.expected_confidence,
                        }
                        if self.prediction.pending is not None else None
                    ),
                    "adjustments_this_episode": dict(self.prediction.adjustments_this_episode),
                    "errors_history": [
                        {
                            "step": item.step,
                            "prediction_error": item.prediction_error,
                            "cause": item.cause,
                            "expected_pos": list(item.expected_pos),
                            "actual_pos": list(item.actual_pos),
                            "expected_damage": item.expected_damage,
                            "actual_damage": item.actual_damage,
                            "source_id": item.source_id,
                            "repaired_param": item.repaired_param,
                        }
                        for item in self.prediction.errors_history
                    ],
                    "max_adjustments_per_cause_per_episode": self.prediction.max_adjustments_per_cause_per_episode,
                },
                "episode_false_trust": self._episode_false_trust,
                "last_evidence_assessment": deepcopy(self._last_evidence_assessment),
                "tii": self.tii.to_dict(),
            }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "NPCBrain":
        """Restore a strict Schema v3 NPCBrain checkpoint."""
        if not isinstance(data, dict):
            raise ValueError("SENTIENCE_ERR_CORRUPT_SNAPSHOT")
        if "state_version" not in data:
            raise ValueError("SENTIENCE_ERR_LEGACY_FORMAT")
        state_version = data["state_version"]
        if state_version is None:
            raise ValueError("SENTIENCE_ERR_CORRUPT_SNAPSHOT")
        if not isinstance(state_version, int) or isinstance(state_version, bool):
            raise ValueError("SENTIENCE_ERR_CORRUPT_SNAPSHOT")
        if state_version < 3:
            raise ValueError("SENTIENCE_ERR_LEGACY_FORMAT")
        if state_version > 3:
            raise ValueError("SENTIENCE_ERR_FUTURE_FORMAT")
        if "ticks_per_game_day" not in data or "tii" not in data or "seed" not in data:
            raise ValueError("SENTIENCE_ERR_CORRUPT_SNAPSHOT")
        b_raw = data.get("budget", {})
        budget = BudgetConfig(**b_raw) if b_raw else BudgetConfig()
        h_raw = data.get("homeostasis", {})
        brain = cls(
            seed=int(data.get("seed", 0)),
            max_energy=float(h_raw.get("max_energy", 100.0)),
            budget=budget,
            persist_trust=bool(data.get("persist_trust", True)),
            thread_safe=bool(data.get("thread_safe", False)),
            ticks_per_game_day=data["ticks_per_game_day"],
        )
        hs = brain.homeostasis.state
        hs.energy = float(h_raw.get("energy", hs.max_energy))
        hs.stress = float(h_raw.get("stress", 0.0))
        hs.confidence = float(h_raw.get("confidence", 0.7))
        hs.uncertainty = float(h_raw.get("uncertainty", 0.5))
        hs.memory_pressure = float(h_raw.get("memory_pressure", 0.0))
        hs.goal_progress = float(h_raw.get("goal_progress", 0.0))
        tii_raw = data.get("tii")
        if not isinstance(tii_raw, dict):
            raise ValueError("SENTIENCE_ERR_CORRUPT_SNAPSHOT")
        if tii_raw.get("ticks_per_game_day") != data["ticks_per_game_day"]:
            raise ValueError("SENTIENCE_ERR_CORRUPT_SNAPSHOT")
        brain.tii = TIIEngine.from_dict(tii_raw)

        for c_raw in data.get("cells", []):
            coord = (int(c_raw["coord"][0]), int(c_raw["coord"][1]))
            sc_raw = c_raw.get("sign_claim")
            sc = SignClaim(kind=sc_raw["kind"], x=int(sc_raw["x"]), y=int(sc_raw["y"])) if sc_raw else None
            bc = BeliefCell(
                coord=coord,
                tile_type=str(c_raw["tile_type"]),
                overlay=c_raw.get("overlay"),
                sign_claim=sc,
                sign_source=c_raw.get("sign_source"),
                first_seen_step=int(c_raw.get("first_seen_step", 0)),
                last_seen_step=int(c_raw.get("last_seen_step", 0)),
                confidence=float(c_raw.get("confidence", 1.0)),
                source_type=str(c_raw.get("source_type", "direct")),
                observed_damage=float(c_raw.get("observed_damage", 0.0)),
                gate_open=c_raw.get("gate_open"),
                relay_active=c_raw.get("relay_active"),
            )
            brain.beliefs.cells[coord] = bc
            brain.beliefs._update_special_index(coord, None, bc.tile_type)

        for sid, s_raw in data.get("sources", {}).items():
            brain.beliefs.evidence.sources[sid] = SourceTrust(
                source_id=sid,
                trust_score=float(s_raw["trust_score"]),
                claims_made=int(s_raw.get("claims_made", 0)),
                claims_supported=int(s_raw.get("claims_supported", 0)),
                claims_contradicted=int(s_raw.get("claims_contradicted", 0)),
            )

        for pc_raw in data.get("pending_claims", []):
            coord = (int(pc_raw["coord"][0]), int(pc_raw["coord"][1]))
            pc = PendingClaim(
                coord=coord,
                claimed_kind=str(pc_raw["claimed_kind"]),
                source_id=str(pc_raw["source_id"]),
                step_received=int(pc_raw["step_received"]),
            )
            brain.beliefs.evidence.pending_claims.setdefault(coord, []).append(pc)
            brain.beliefs.evidence._total_pending_count += 1

        belief_runtime = data.get("belief_store_runtime", {})
        brain.beliefs.boundary_changed = bool(belief_runtime.get("boundary_changed", False))
        brain.beliefs.contradictions_detected = int(belief_runtime.get("contradictions_detected", 0))
        brain.beliefs.total_updates_applied = int(belief_runtime.get("total_updates_applied", 0))
        brain.beliefs.total_updates_dropped_by_budget = int(
            belief_runtime.get("total_updates_dropped_by_budget", 0)
        )
        brain.beliefs.map_version = int(belief_runtime.get("map_version", len(brain.beliefs.cells)))
        evidence_runtime = belief_runtime.get("evidence", {})
        brain.beliefs.evidence.deceptions_detected = int(evidence_runtime.get("deceptions_detected", 0))
        brain.beliefs.evidence.deceptions_encountered = int(evidence_runtime.get("deceptions_encountered", 0))
        brain.beliefs.evidence.false_trust_events = int(evidence_runtime.get("false_trust_events", 0))
        brain.beliefs.evidence.stale_claims_expired = int(evidence_runtime.get("stale_claims_expired", 0))
        brain.beliefs.evidence._total_pending_count = int(
            evidence_runtime.get("total_pending_count", brain.beliefs.evidence._total_pending_count)
        )

        p_raw = data.get("prediction", {})
        brain.prediction.learned_hazard_cost = float(p_raw.get("learned_hazard_cost", 5.0))
        brain.prediction.learned_crack_cost = float(p_raw.get("learned_crack_cost", 3.0))
        brain.prediction.total_errors_recorded = int(p_raw.get("total_errors_recorded", 0))
        brain.prediction.total_nonzero_errors = int(p_raw.get("total_nonzero_errors", 0))

        sm_raw = data.get("self_model", {})
        sm = brain.self_model
        sm.total_prediction_count = int(sm_raw.get("total_prediction_count", 0))
        sm.total_prediction_correct = int(sm_raw.get("total_prediction_correct", 0))
        sm.total_brier_sum = float(sm_raw.get("total_brier_sum", 0.0))
        sm.stuck_events_count = int(sm_raw.get("stuck_events_count", 0))
        sm.escape_successes_count = int(sm_raw.get("escape_successes_count", 0))
        sm.deception_detected_count = int(sm_raw.get("deception_detected_count", 0))
        sm.deception_encountered_count = int(sm_raw.get("deception_encountered_count", 0))
        sm.false_trust_count = int(sm_raw.get("false_trust_count", 0))
        for k, v in sm_raw.get("scenarios", {}).items():
            sm.scenarios[k] = ScenarioStats(
                episodes=int(v["episodes"]),
                successes=int(v["successes"]),
                total_steps_on_success=int(v["total_steps_on_success"]),
            )

        brain.demoted_goals = {(int(g[0]), int(g[1])) for g in data.get("demoted_goals", [])}
        brain.last_energy = float(data.get("last_energy", hs.max_energy))
        lt = data.get("last_target")
        brain.last_target = (int(lt[0]), int(lt[1])) if lt else None
        brain.total_ticks = int(data.get("total_ticks", 0))
        active_destination = data.get("active_destination")
        brain._active_destination = (int(active_destination[0]), int(active_destination[1])) if active_destination else None
        brain._active_subgoal = data.get("active_subgoal")
        active_goal_raw = data.get("active_goal")
        brain._active_goal = (Subgoal(str(active_goal_raw["kind"]), (int(active_goal_raw["cell"][0]), int(active_goal_raw["cell"][1])), int(active_goal_raw["priority"]), int(active_goal_raw["set_at_step"])) if active_goal_raw else None)
        brain._active_goal_expires_at = int(data.get("active_goal_expires_at", 0))
        brain._goal_switch_count = int(data.get("goal_switch_count", 0))
        brain._goal_switch_steps = deque((int(v) for v in data.get("goal_switch_steps", [])), maxlen=20)
        brain._goal_lock_until = int(data.get("goal_lock_until", 0))
        brain._goal_invalidated_pending = bool(data.get("goal_invalidated_pending", False))
        brain._position_history = deque(
            ((int(pos[0]), int(pos[1])) for pos in data.get("position_history", [])), maxlen=3
        )
        brain._last_tick_was_safety_redirect = bool(data.get("last_tick_was_safety_redirect", False))
        brain._gamble_active = bool(data.get("gamble_active", False))
        brain._gamble_burst_remaining = int(data.get("gamble_burst_remaining", 0))
        score = data.get("gamble_frontier_score")
        brain._gamble_frontier_score = float(score) if score is not None else None
        brain._gamble_exit_reason = data.get("gamble_exit_reason")
        brain._consecutive_wait_count = int(data.get("consecutive_wait_count", 0))
        brain._anti_freeze_triggered = bool(data.get("anti_freeze_triggered", False))

        # Restore deterministic RNG continuation, not merely its original seed.
        def _as_tuple_tree(value):
            if isinstance(value, list):
                return tuple(_as_tuple_tree(item) for item in value)
            return value

        if data.get("rng_state") is not None:
            brain.rng.setstate(_as_tuple_tree(data["rng_state"]))

        anti_raw = data.get("anti_stuck", {})
        anti = brain.anti_stuck
        anti.stall_threshold = int(anti_raw.get("stall_threshold", anti.stall_threshold))
        anti.oscillation_window = int(anti_raw.get("oscillation_window", anti.oscillation_window))
        anti.history = deque(
            ((int(pos[0]), int(pos[1])) for pos in anti_raw.get("history", [])),
            maxlen=max(anti.stall_threshold, anti.oscillation_window),
        )
        anti.blocked_streak = int(anti_raw.get("blocked_streak", 0))
        anti.path_fail_streak = int(anti_raw.get("path_fail_streak", 0))
        anti.blacklist = {
            (int(item["coord"][0]), int(item["coord"][1])): int(item["expires_at"])
            for item in anti_raw.get("blacklist", [])
        }
        anti.stuck_events = int(anti_raw.get("stuck_events", 0))
        anti.escape_attempts = int(anti_raw.get("escape_attempts", 0))
        anti.escape_successes = int(anti_raw.get("escape_successes", 0))
        start_pos = anti_raw.get("active_escape_start_pos")
        anti._active_escape_start_pos = (
            (int(start_pos[0]), int(start_pos[1])) if start_pos is not None else None
        )
        active_step = anti_raw.get("active_escape_step")
        anti._active_escape_step = int(active_step) if active_step is not None else None

        nav_raw = data.get("navigator", {})
        cached_path = nav_raw.get("cached_path")
        brain.navigator._set_cached_path(
            [(int(pos[0]), int(pos[1])) for pos in cached_path]
            if cached_path is not None else None
        )
        cached_goal = nav_raw.get("cached_goal")
        brain.navigator.cached_goal = (
            (int(cached_goal[0]), int(cached_goal[1])) if cached_goal is not None else None
        )
        brain.navigator.last_plan_step = int(nav_raw.get("last_plan_step", -999))
        brain.navigator.cached_map_version = int(nav_raw.get("cached_map_version", brain.beliefs.map_version))
        brain.navigator.replans_per_episode = int(nav_raw.get("replans_per_episode", 0))
        brain.navigator.info_loss_decisions = int(nav_raw.get("info_loss_decisions", 0))
        brain.navigator.total_nodes_expanded = int(nav_raw.get("total_nodes_expanded", 0))

        meta_raw = data.get("meta", {})
        brain.meta.consecutive_astar_failures = int(meta_raw.get("consecutive_astar_failures", 0))
        brain.meta.total_interventions = int(meta_raw.get("total_interventions", 0))

        prediction_raw = data.get("prediction_runtime", {})
        pending_raw = prediction_raw.get("pending")
        if pending_raw is not None:
            brain.prediction.pending = PredictionRecord(
                step=int(pending_raw["step"]),
                action=ActionType(pending_raw["action"]),
                current_pos=(int(pending_raw["current_pos"][0]), int(pending_raw["current_pos"][1])),
                expected_pos=(int(pending_raw["expected_pos"][0]), int(pending_raw["expected_pos"][1])),
                expected_passable=bool(pending_raw["expected_passable"]),
                expected_damage=float(pending_raw.get("expected_damage", 0.0)),
                used_source=pending_raw.get("used_source"),
                expected_confidence=float(pending_raw.get("expected_confidence", 0.8)),
            )
        brain.prediction.adjustments_this_episode = {
            str(key): int(value)
            for key, value in prediction_raw.get("adjustments_this_episode", {}).items()
        }
        brain.prediction.max_adjustments_per_cause_per_episode = int(
            prediction_raw.get(
                "max_adjustments_per_cause_per_episode",
                brain.prediction.max_adjustments_per_cause_per_episode,
            )
        )
        brain.prediction.errors_history.clear()
        for item in prediction_raw.get("errors_history", []):
            brain.prediction.errors_history.append(PredictionErrorResult(
                step=int(item["step"]),
                prediction_error=float(item["prediction_error"]),
                cause=str(item["cause"]),
                expected_pos=(int(item["expected_pos"][0]), int(item["expected_pos"][1])),
                actual_pos=(int(item["actual_pos"][0]), int(item["actual_pos"][1])),
                expected_damage=float(item["expected_damage"]),
                actual_damage=float(item["actual_damage"]),
                source_id=item.get("source_id"),
                repaired_param=item.get("repaired_param"),
            ))

        brain._episode_false_trust = int(data.get("episode_false_trust", 0))
        brain._last_evidence_assessment = deepcopy(data.get("last_evidence_assessment"))
        return brain


class Brain:
    """Small deterministic text-event interface for quick NPC prototypes."""

    _THREAT_CUES = frozenset(
        {
            "attack",
            "attacked",
            "attacks",
            "danger",
            "dangerous",
            "drawn",
            "fight",
            "fighting",
            "gun",
            "threat",
            "threatening",
            "weapon",
            "sword",
        }
    )
    _THEFT_CUES = frozenset(
        {"rob", "robbed", "robbing", "steal", "stealing", "steals", "stole", "stolen", "theft"}
    )
    _APPROACH_CUES = frozenset({"approach", "approaches", "arrives", "hello", "waves"})
    _ACTIONS = {
        "guard": {"threat": "warn", "theft": "warn"},
        "merchant": {"threat": "call_for_help", "theft": "confront"},
        "child": {"threat": "flee", "theft": "tell_adult"},
        "scholar": {"threat": "investigate", "theft": "investigate"},
        "neutral": {"threat": "warn", "theft": "investigate"},
    }

    def __init__(self, personality: str = "neutral") -> None:
        if not isinstance(personality, str):
            raise TypeError("personality must be a string.")
        if not personality.strip():
            raise ValueError("personality must not be empty.")
        self.personality = personality.strip()
        self._personality_tokens = set(re.findall(r"[a-z0-9]+", personality.casefold()))
        self._event: Optional[str] = None
        self._pending_decision: Optional[Dict[str, Any]] = None
        self._pending_record_id: Optional[int] = None
        self._audit = AuditTrail()

    def observe(self, event: str) -> None:
        if not isinstance(event, str):
            raise TypeError("event must be a string.")
        if not event.strip():
            raise ValueError("event must not be empty.")
        self._event = event
        self._pending_decision = None
        self._pending_record_id = None

    def think(self) -> Dict[str, Any]:
        if self._event is None:
            raise RuntimeError("Observe an event before asking the Brain to think.")

        tokens = set(re.findall(r"[a-z0-9]+", self._event.casefold()))
        threat_cues = sorted(tokens & self._THREAT_CUES)
        theft_cues = sorted(tokens & self._THEFT_CUES)
        approach_cues = sorted(tokens & self._APPROACH_CUES)
        role = next(
            (candidate for candidate in ("guard", "merchant", "child", "scholar") if candidate in self._personality_tokens),
            "neutral",
        )

        if threat_cues:
            category = "threat"
            matched_cues = threat_cues
            confidence = 0.87
            reasoning = f"Threat cues ({', '.join(threat_cues)}) activate the {role} response."
            action = self._ACTIONS[role]["threat"]
        elif theft_cues:
            category = "theft"
            matched_cues = theft_cues
            confidence = 0.91
            reasoning = f"Theft cues ({', '.join(theft_cues)}) activate the {role} response."
            action = self._ACTIONS[role]["theft"]
        elif approach_cues:
            category = "approach"
            matched_cues = approach_cues
            confidence = 0.72
            reasoning = "A social approach was observed; use a neutral greeting."
            action = "greet"
        else:
            category = "unknown"
            matched_cues = []
            confidence = 0.55
            reasoning = "No configured event cue matched; use the conservative observe action."
            action = "observe"

        evidence = [self._event]
        if matched_cues:
            evidence.append(f"Matched {category} cues: {', '.join(matched_cues)}")
        decision = {
            "action": action,
            "confidence": confidence,
            "reasoning": [reasoning],
            "evidence": evidence,
        }
        self._pending_decision = decision
        self._pending_record_id = self._audit.record_decision(self._event, decision)
        return deepcopy(decision)

    def act(self, decision: Dict[str, Any]) -> None:
        if not isinstance(decision, dict):
            raise TypeError("decision must be the dictionary returned by think().")
        if self._pending_decision is None or self._pending_record_id is None:
            raise RuntimeError("Think about an event before acting on its decision.")
        if decision != self._pending_decision:
            raise ValueError("decision does not match the latest pending decision.")

        self._audit.mark_acted(self._pending_record_id)
        self._pending_decision = None
        self._pending_record_id = None

    def audit_trail(self) -> List[Dict[str, Any]]:
        """Return detached decision history; ``decided`` means generated, not pending.

        Only the latest decision for the current observation can be passed to
        ``act``. Older ``decided`` records remain historical and are not
        implicitly executed or marked cancelled when a newer thought is made.
        """
        return self._audit.to_list()


def observe(brain: Brain, event: str) -> None:
    brain.observe(event)


def think(brain: Brain) -> Dict[str, Any]:
    return brain.think()


def act(brain: Brain, decision: Dict[str, Any]) -> None:
    brain.act(decision)

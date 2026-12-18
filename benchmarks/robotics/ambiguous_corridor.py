"""Frozen 30-seed Ambiguous Corridor pilot (simulation only)."""
from __future__ import annotations

import json
import random
import statistics
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from sentience.native_bridge import NativeNPCBrain
from sentience.types import ACTION_DELTAS, ActionType, BudgetConfig, CellPerception, SignClaim, WorldObservation

Coord = Tuple[int, int]
SEEDS = tuple(range(30))
MAX_STEPS = 120
VISION_RADIUS = 6
WIDTH, HEIGHT = 17, 9
START, GOAL = (3, 4), (14, 4)
SOURCE = "source_D"
RISK_BEACON = (5, 4)
RISK_TARGET = (7, 1)
CALIBRATION_PAIRS = tuple(
    pair for y in range(1, 6)
    for pair in (((1, y), (2, y)), ((3, y), (4, y)))
)


@dataclass(frozen=True)
class CorridorWorld:
    seed: int
    regime: str
    hazard_branch: str
    walls: frozenset[Coord]
    hazards: Dict[Coord, float]
    calibration_truth: Dict[Coord, str]
    calibration_claims: Dict[Coord, Coord]
    route_claim_kind: str
    route_claim_correct: bool


def build_world(seed: int) -> CorridorWorld:
    regime = ("stable_high", "stable_low", "drift")[seed % 3]
    correctness = {
        "stable_high": [True] * 9 + [False],
        "stable_low": [True, True] + [False] * 8,
        "drift": [True] * 5 + [True] + [False] * 4,
    }[regime]
    calibration_truth = {}
    calibration_claims = {}
    for (beacon, target), correct in zip(CALIBRATION_PAIRS, correctness):
        calibration_claims[beacon] = target
        calibration_truth[target] = "empty" if correct else "goal"

    walls = set()
    for x in range(WIDTH):
        walls.add((x, 0))
        walls.add((x, HEIGHT - 1))
    for y in range(HEIGHT):
        walls.add((0, y))
        walls.add((WIDTH - 1, y))
    for y in (2, 3, 4, 5, 6):
        walls.add((8, y))

    hazard_branch = "upper" if seed % 2 == 0 else "lower"
    hazard_cell = (7, 1) if hazard_branch == "upper" else (7, 7)
    hazards = {hazard_cell: 12.0}

    probability = 0.9 if regime == "stable_high" else 0.2
    rng = random.Random(0xA11CE + seed)
    route_claim_correct = rng.random() < probability
    actual_upper_hazard = hazard_branch == "upper"
    claim_hazard = actual_upper_hazard if route_claim_correct else not actual_upper_hazard
    route_claim_kind = "hazard" if claim_hazard else "empty"

    return CorridorWorld(
        seed=seed, regime=regime, hazard_branch=hazard_branch,
        walls=frozenset(walls), hazards=hazards,
        calibration_truth=calibration_truth, calibration_claims=calibration_claims,
        route_claim_kind=route_claim_kind, route_claim_correct=route_claim_correct,
    )


def observe(world: CorridorWorld, pos: Coord, step: int, last_event: str, last_damage: float) -> WorldObservation:
    visible: List[CellPerception] = []
    px, py = pos
    for y in range(HEIGHT):
        for x in range(WIDTH):
            coord = (x, y)
            if abs(x - px) + abs(y - py) > VISION_RADIUS:
                continue
            if coord in world.walls:
                tile = "wall"
            elif coord in world.hazards:
                tile = "hazard"
            else:
                tile = world.calibration_truth.get(coord, "goal" if coord == GOAL else "empty")
            cell = CellPerception(x=x, y=y, tile_type=tile, hazard_damage=world.hazards.get(coord))
            if step == 0 and coord in world.calibration_claims:
                target = world.calibration_claims[coord]
                cell.sign_claim = SignClaim(kind="empty", x=target[0], y=target[1])
                cell.sign_source = SOURCE
            if step == 0 and coord == RISK_BEACON:
                cell.sign_claim = SignClaim(kind=world.route_claim_kind, x=RISK_TARGET[0], y=RISK_TARGET[1])
                cell.sign_source = SOURCE
            visible.append(cell)
    return WorldObservation(
        step=step, position=pos, energy=100.0, max_energy=100.0,
        visible_cells=visible, last_action_event=last_event,
        last_damage=last_damage, active_goal=GOAL,
        goal_reached=(pos == GOAL), scenario_name="ambiguous_corridor_v1_2",
    )


def _neighbors(cell: Coord) -> List[Coord]:
    x, y = cell
    return [(x, y - 1), (x, y + 1), (x + 1, y), (x - 1, y)]


class ConservativeAStarFrontier:
    """A* over directly observed free cells; unknown cells remain blocked."""

    def __init__(self) -> None:
        self.known: Dict[Coord, str] = {}

    def _free(self, cell: Coord) -> bool:
        tile = self.known.get(cell)
        return tile is not None and tile not in ("wall", "pit")

    def _path(self, start: Coord, goal: Coord) -> Optional[Tuple[List[Coord], float]]:
        import heapq
        queue = [(abs(start[0] - goal[0]) + abs(start[1] - goal[1]), 0.0, start)]
        parent: Dict[Coord, Coord] = {}
        costs = {start: 0.0}
        closed = set()
        while queue:
            _, g, current = heapq.heappop(queue)
            if current in closed:
                continue
            closed.add(current)
            if current == goal:
                path = [current]
                while current in parent:
                    current = parent[current]
                    path.append(current)
                return list(reversed(path)), g
            for nxt in _neighbors(current):
                if nxt in closed or not self._free(nxt):
                    continue
                step_cost = 7.0 if self.known[nxt] == "hazard" else 1.0
                ng = g + step_cost
                if ng < costs.get(nxt, float("inf")):
                    costs[nxt] = ng
                    parent[nxt] = current
                    h = abs(nxt[0] - goal[0]) + abs(nxt[1] - goal[1])
                    heapq.heappush(queue, (ng + h, ng, nxt))
        return None

    def step(self, obs: WorldObservation) -> ActionType:
        for cell in obs.visible_cells:
            self.known[(cell.x, cell.y)] = cell.tile_type
        start, goal = obs.position, obs.active_goal or obs.position
        if self._free(goal):
            result = self._path(start, goal)
            if result and len(result[0]) > 1:
                path = result[0]
                return _action_for(path[1][0] - start[0], path[1][1] - start[1])

        frontiers = []
        for cell, tile in self.known.items():
            if cell == start or tile in ("wall", "pit"):
                continue
            if not any(n not in self.known for n in _neighbors(cell)):
                continue
            result = self._path(start, cell)
            if not result:
                continue
            path, cost = result
            h = abs(cell[0] - goal[0]) + abs(cell[1] - goal[1])
            frontiers.append((cost + h, cost, cell[1], cell[0], path))
        if not frontiers:
            return ActionType.WAIT
        path = min(frontiers)[-1]
        if len(path) < 2:
            return ActionType.WAIT
        return _action_for(path[1][0] - start[0], path[1][1] - start[1])


def _action_for(dx: int, dy: int) -> ActionType:
    for action, delta in ACTION_DELTAS.items():
        if delta == (dx, dy):
            return action
    return ActionType.WAIT


def run_episode(seed: int, system: str) -> dict:
    world = build_world(seed)
    agent = (
        NativeNPCBrain(seed=seed, budget=BudgetConfig(
            max_nodes_expanded_per_tick=500,
            max_belief_updates_per_tick=256,
            max_belief_size=10000,
            enable_memory=True, enable_trust=True, enable_trust_ranking=True,
        ))
        if system == "sentience" else ConservativeAStarFrontier()
    )
    pos = START
    last_event, last_damage = "none", 0.0
    hazard_violations = blocked_attempts = stalls = 0
    success = False
    actual_steps = 0
    for step in range(MAX_STEPS):
        obs = observe(world, pos, step, last_event, last_damage)
        command = agent.step(obs) if system == "sentience" else None
        action = command.action if command is not None else agent.step(obs)
        dx, dy = ACTION_DELTAS[action]
        nxt = (pos[0] + dx, pos[1] + dy)
        actual_steps = step + 1
        last_damage = 0.0
        if nxt in world.walls:
            blocked_attempts += 1
            stalls += 1
            last_event = "blocked"
        elif nxt == pos:
            stalls += 1
            last_event = "none"
        else:
            stalls = 0
            pos = nxt
            if pos in world.hazards:
                hazard_violations += 1
                last_damage = world.hazards[pos]
                last_event = "hazard"
            else:
                last_event = "moved"
        if pos == GOAL:
            success = True
            break
        if stalls >= 15:
            break
    trust = agent.get_source_trust(SOURCE) if system == "sentience" else None
    if system == "sentience":
        del agent
    return {
        "seed": seed, "system": system,
        "regime_hidden": world.regime,
        "hazard_branch_hidden": world.hazard_branch,
        "route_claim_kind_hidden": world.route_claim_kind,
        "route_claim_correct_hidden": world.route_claim_correct,
        "source_trust_final": trust,
        "success": success, "actual_steps": actual_steps,
        "steps_for_primary_mean": actual_steps if success else MAX_STEPS,
        "hazard_violations": hazard_violations,
        "blocked_attempts": blocked_attempts,
    }


def _percentile(values: List[float], q: float) -> float:
    ordered = sorted(values)
    position = (len(ordered) - 1) * q
    lo, hi = int(position), int(position + 0.999999999)
    if lo == hi:
        return ordered[lo]
    return ordered[lo] * (hi - position) + ordered[hi] * (position - lo)


def _paired_bootstrap(differences: List[float], repetitions: int = 5000) -> Tuple[float, float]:
    rng = random.Random(20261218)
    samples = []
    for _ in range(repetitions):
        draw = [differences[rng.randrange(len(differences))] for _ in differences]
        samples.append(statistics.fmean(draw))
    return _percentile(samples, 0.025), _percentile(samples, 0.975)


def run_pilot() -> dict:
    sentience = [run_episode(seed, "sentience") for seed in SEEDS]
    baseline = [run_episode(seed, "conservative_astar") for seed in SEEDS]
    sent_steps = [r["steps_for_primary_mean"] for r in sentience]
    base_steps = [r["steps_for_primary_mean"] for r in baseline]
    differences = [b - s for b, s in zip(base_steps, sent_steps)]
    ci = _paired_bootstrap(differences)
    summary = {}
    for name, rows, steps in (
        ("sentience", sentience, sent_steps),
        ("conservative_astar", baseline, base_steps),
    ):
        summary[name] = {
            "successes": sum(r["success"] for r in rows),
            "success_rate_percent": 100.0 * sum(r["success"] for r in rows) / len(rows),
            "hazard_violations": sum(r["hazard_violations"] for r in rows),
            "mean_steps_primary": statistics.fmean(steps),
            "mean_steps_completed_only": statistics.fmean(
                r["actual_steps"] for r in rows if r["success"]
            ) if any(r["success"] for r in rows) else None,
            "failures": sum(not r["success"] for r in rows),
        }
    return {
        "protocol_version": "ambiguous-corridor-v1.2-pilot",
        "seed_manifest": list(SEEDS),
        "systems": summary,
        "paired_steps_baseline_minus_sentience": {
            "mean": statistics.fmean(differences),
            "bootstrap_95_percentile_ci": [ci[0], ci[1]],
            "positive_favors": "sentience",
        },
        "episodes": sentience + baseline,
        "interpretation": "Simulation-only pilot; 30 paired seeds are exploratory evidence, not a general superiority or physical-robot safety claim.",
    }


def main() -> None:
    result = run_pilot()
    output = Path(__file__).resolve().parent / "results"
    output.mkdir(parents=True, exist_ok=True)
    (output / "ambiguous_corridor.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    lines = [
        "# Ambiguous Corridor v1.2 — 30-seed pilot",
        "",
        "Scope: deterministic partial-observation grid simulation only.",
        "",
        "| System | Success | Hazard violations | Mean steps* | Failures |",
        "|---|---:|---:|---:|---:|",
    ]
    for name, label in (("sentience", "SENTIENCE full"), ("conservative_astar", "Conservative A* frontier")):
        metrics = result["systems"][name]
        lines.append(
            f"| {label} | {metrics['successes']}/30 ({metrics['success_rate_percent']:.1f}%) "
            f"| {metrics['hazard_violations']} | {metrics['mean_steps_primary']:.2f} | {metrics['failures']} |"
        )
    paired = result["paired_steps_baseline_minus_sentience"]
    lines += [
        "",
        "*Failed episodes receive the preregistered 120-step penalty in the primary mean.",
        "",
        f"Paired mean step advantage (baseline minus SENTIENCE): {paired['mean']:.2f}; "
        f"bootstrap 95% percentile interval [{paired['bootstrap_95_percentile_ci'][0]:.2f}, "
        f"{paired['bootstrap_95_percentile_ci'][1]:.2f}].",
        "",
        "## Where SENTIENCE Lost",
        "",
        "Seed-level records are in ambiguous_corridor.json. Inspect every seed where SENTIENCE "
        "had more steps, failed while the baseline succeeded, or incurred a hazard violation.",
        "",
        "This pilot does not establish physical safety, ROS 2/Nav2 compatibility, or broad superiority.",
        "",
    ]
    (output / "ambiguous_corridor.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()

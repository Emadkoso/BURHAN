"""Deterministic, offline grid-world harness for the embodied adapter.

This is a small contract-test simulator, not a physical robot model or driver.
The host owns intent validation and state transitions.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Mapping, Tuple

from sentience.embodied import UniversalEmbodiedAdapter

Position = Tuple[int, int]
DIRECTIONS: Mapping[str, Position] = {
    "north": (0, 1),
    "east": (1, 0),
    "south": (0, -1),
    "west": (-1, 0),
}


@dataclass
class DeterministicGridWorld:
    width: int
    height: int
    position: Position = (0, 0)
    obstacles: Tuple[Position, ...] = ()

    def __post_init__(self) -> None:
        if self.width <= 0 or self.height <= 0:
            raise ValueError("world dimensions must be positive")
        self.obstacles = tuple(sorted(set(self.obstacles)))
        self._validate_position(self.position)
        for obstacle in self.obstacles:
            self._validate_position(obstacle)

    def _validate_position(self, position: Position) -> None:
        x, y = position
        if not (0 <= x < self.width and 0 <= y < self.height):
            raise ValueError("position must be inside world bounds")

    def observe(self) -> Dict[str, Any]:
        return {
            "position": [self.position[0], self.position[1]],
            "world_size": [self.width, self.height],
            "obstacles": [[x, y] for x, y in self.obstacles],
        }

    def apply_host_intent(self, intent: Mapping[str, Any]) -> bool:
        """Validate and apply exactly one cardinal grid step; never actuates hardware."""
        if set(intent) != {"action", "direction"} or intent.get("action") != "move":
            return False
        direction = intent.get("direction")
        delta = DIRECTIONS.get(direction) if isinstance(direction, str) else None
        if delta is None:
            return False
        candidate = (self.position[0] + delta[0], self.position[1] + delta[1])
        if not (0 <= candidate[0] < self.width and 0 <= candidate[1] < self.height):
            return False
        if candidate in self.obstacles:
            return False
        self.position = candidate
        return True


def replay_trace(
    actions: Iterable[Mapping[str, Any]],
    *,
    width: int = 5,
    height: int = 5,
    start: Position = (0, 0),
    obstacles: Tuple[Position, ...] = (),
) -> List[Dict[str, Any]]:
    """Run a deterministic action trace through adapter and host simulator."""
    world = DeterministicGridWorld(width, height, start, obstacles)
    adapter = UniversalEmbodiedAdapter("deterministic_grid_world")
    records: List[Dict[str, Any]] = []
    for sequence, action in enumerate(actions):
        observation = adapter.observe(sequence, world.observe())
        decision = adapter.decide(action)
        accepted = world.apply_host_intent(decision.intent)
        adapter.feedback(decision.decision_id, "completed" if accepted else "rejected")
        records.append({
            "sequence": observation.sequence,
            "observation_position": tuple(observation.state["position"]),
            "intent": dict(decision.intent),
            "accepted": accepted,
            "result_position": world.position,
        })
    return records

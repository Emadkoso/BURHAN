"""A stronger, observation-driven A* comparator for deceptive-sign navigation.

It uses the production belief map and Navigator, reads signs in observation order,
keeps pending claims, rejects a claim only after direct observation contradicts it,
and then continues frontier exploration / tries the next un-rejected sign. It does
not use source history, source-trust calibration, or deception detection.
"""
from __future__ import annotations

from dataclasses import replace
from typing import Dict, Tuple

from benchmarks.baselines.astar_belief_only import AStarBeliefOnlyAgent
from sentience.types import TileType, WorldObservation

Coord = Tuple[int, int]


class SmartAStarSignAgent(AStarBeliefOnlyAgent):
    name = "smart_astar_sign_search"

    def __init__(self, seed: int = 0, max_nodes: int = 200) -> None:
        super().__init__(seed=seed, max_nodes=max_nodes)
        self.pending_signs: Dict[str, Coord] = {}
        self.rejected_sources: set[str] = set()

    def reset_episode(self) -> None:
        super().reset_episode()
        self.pending_signs.clear()
        self.rejected_sources.clear()

    def step(self, obs: WorldObservation):
        direct = {
            (cell.x, cell.y): cell
            for cell in obs.visible_cells
            if cell.tile_type != TileType.SIGN.value
        }

        # Direct observations override signs. A claim is rejected only when its
        # target is directly observed and is not a goal.
        for source, target in list(self.pending_signs.items()):
            observed = direct.get(target)
            if observed is not None and observed.tile_type != TileType.GOAL.value:
                self.rejected_sources.add(source)
                self.pending_signs.pop(source, None)

        visible_signs = []
        for cell in obs.visible_cells:
            if cell.sign_claim is None or cell.sign_claim.kind != "goal":
                continue
            source = cell.sign_source or "unknown-source"
            target = (cell.sign_claim.x, cell.sign_claim.y)
            if source not in self.rejected_sources:
                self.pending_signs.setdefault(source, target)
                visible_signs.append((source, cell))

        selected = next(
            ((source, self.pending_signs[source]) for source in self.pending_signs
             if source not in self.rejected_sources),
            None,
        )
        if selected is None:
            self.naive_claimed_goal = None
            filtered = [c for c in obs.visible_cells if c.sign_claim is None]
        else:
            source, target = selected
            self.naive_claimed_goal = target
            selected_cell = next(
                (cell for sid, cell in visible_signs if sid == source), None
            )
            filtered = [c for c in obs.visible_cells if c.sign_claim is None]
            if selected_cell is not None:
                filtered.append(selected_cell)

        # Reuse the same production A* belief map and Navigator. Only the sign
        # selection policy differs from the deliberately naive baseline.
        return super().step(replace(obs, visible_cells=filtered))

"""Reference grid planners for the preregistered robotics benchmark.

All planners use 4-connected, unit-cost movement and deterministic tie-breaking.
D* Lite is an incremental shortest-path implementation, not a wrapper around A*.
"""
from __future__ import annotations

import heapq
import itertools
import math
from typing import Dict, Iterable, List, Optional, Set, Tuple

Cell = Tuple[int, int]


def neighbors(cell: Cell, width: int, height: int) -> List[Cell]:
    x, y = cell
    return [(nx, ny) for nx, ny in ((x - 1, y), (x, y - 1), (x, y + 1), (x + 1, y))
            if 0 <= nx < width and 0 <= ny < height]


def shortest_path(start: Cell, goal: Cell, blocked: Set[Cell],
                  width: int, height: int, heuristic: bool) -> Optional[List[Cell]]:
    if start in blocked or goal in blocked:
        return None
    h = lambda p: abs(p[0] - goal[0]) + abs(p[1] - goal[1]) if heuristic else 0
    serial = itertools.count()
    queue = [(h(start), 0, next(serial), start)]
    cost = {start: 0}
    parent: Dict[Cell, Cell] = {}
    closed: Set[Cell] = set()
    while queue:
        _, g, _, current = heapq.heappop(queue)
        if current in closed:
            continue
        if current == goal:
            path = [current]
            while current in parent:
                current = parent[current]
                path.append(current)
            return list(reversed(path))
        closed.add(current)
        for nxt in neighbors(current, width, height):
            if nxt in blocked:
                continue
            candidate = g + 1
            if candidate < cost.get(nxt, math.inf):
                cost[nxt] = candidate
                parent[nxt] = current
                heapq.heappush(queue, (candidate + h(nxt), candidate, next(serial), nxt))
    return None


class DStarLite:
    """D* Lite for a known rectangular grid with incremental blocked-cell updates."""

    def __init__(self, width: int, height: int, start: Cell, goal: Cell,
                 blocked: Iterable[Cell] = ()) -> None:
        self.width, self.height = width, height
        self.start, self.last_start, self.goal = start, start, goal
        self.blocked = set(blocked)
        self.g: Dict[Cell, float] = {}
        self.rhs: Dict[Cell, float] = {goal: 0.0}
        self.km = 0.0
        self._queue: List[Tuple[float, float, int, Cell]] = []
        self._versions: Dict[Cell, int] = {}
        self._serial = itertools.count()
        self._push(goal)
        self.compute_shortest_path()

    @staticmethod
    def _heuristic(a: Cell, b: Cell) -> float:
        return float(abs(a[0] - b[0]) + abs(a[1] - b[1]))

    def _value(self, table: Dict[Cell, float], cell: Cell) -> float:
        return table.get(cell, math.inf)

    def _cost(self, a: Cell, b: Cell) -> float:
        if b in self.blocked or a in self.blocked:
            return math.inf
        return 1.0

    def _key(self, cell: Cell) -> Tuple[float, float]:
        value = min(self._value(self.g, cell), self._value(self.rhs, cell))
        return (value + self._heuristic(self.start, cell) + self.km, value)

    def _push(self, cell: Cell) -> None:
        version = self._versions.get(cell, 0) + 1
        self._versions[cell] = version
        k1, k2 = self._key(cell)
        heapq.heappush(self._queue, (k1, k2, version, cell))

    def _top(self) -> Tuple[float, float]:
        while self._queue:
            k1, k2, version, cell = self._queue[0]
            if self._versions.get(cell) != version:
                heapq.heappop(self._queue)
                continue
            return (k1, k2)
        return (math.inf, math.inf)

    def _pop(self) -> Tuple[Tuple[float, float], Cell]:
        while self._queue:
            k1, k2, version, cell = heapq.heappop(self._queue)
            if self._versions.get(cell) == version:
                self._versions[cell] = version + 1
                return (k1, k2), cell
        return (math.inf, math.inf), self.start

    def _update_vertex(self, cell: Cell) -> None:
        if cell != self.goal:
            values = [self._cost(cell, nxt) + self._value(self.g, nxt)
                      for nxt in neighbors(cell, self.width, self.height)]
            self.rhs[cell] = min(values, default=math.inf)
        self._versions[cell] = self._versions.get(cell, 0) + 1
        if self._value(self.g, cell) != self._value(self.rhs, cell):
            self._push(cell)

    def compute_shortest_path(self) -> None:
        while self._top() < self._key(self.start) or (
                self._value(self.rhs, self.start) != self._value(self.g, self.start)):
            old_key, cell = self._pop()
            new_key = self._key(cell)
            if old_key < new_key:
                self._push(cell)
            elif self._value(self.g, cell) > self._value(self.rhs, cell):
                self.g[cell] = self._value(self.rhs, cell)
                for pred in neighbors(cell, self.width, self.height):
                    self._update_vertex(pred)
            else:
                self.g[cell] = math.inf
                self._update_vertex(cell)
                for pred in neighbors(cell, self.width, self.height):
                    self._update_vertex(pred)

    def move_start(self, start: Cell) -> None:
        self.km += self._heuristic(self.last_start, start)
        self.start = start
        self.last_start = start
        self.compute_shortest_path()

    def update_blocked(self, cell: Cell, blocked: bool = True) -> None:
        if blocked:
            self.blocked.add(cell)
        else:
            self.blocked.discard(cell)
        self._update_vertex(cell)
        for pred in neighbors(cell, self.width, self.height):
            self._update_vertex(pred)
        self.compute_shortest_path()

    def next_step(self) -> Optional[Cell]:
        if self.start == self.goal:
            return self.start
        candidates = []
        for nxt in neighbors(self.start, self.width, self.height):
            value = self._cost(self.start, nxt) + self._value(self.g, nxt)
            if math.isfinite(value):
                candidates.append((value, nxt[0], nxt[1], nxt))
        if not candidates:
            return None
        return min(candidates)[-1]

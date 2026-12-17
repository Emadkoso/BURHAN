"""Deterministic software-only humanoid daily-life scenario simulator.

This is a task-and-kinematics test harness, not a validated multibody,
musculoskeletal, contact-dynamics, or real-robot model. The host owns all
safety decisions; adapter intents are descriptive and never actuate hardware.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import hashlib
import json
import math
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from sentience.embodied import UniversalEmbodiedAdapter


def _finite(value: float, name: str) -> float:
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(name + " must be finite")
    return value


def _distance(a: Tuple[float, float], b: Tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


@dataclass(frozen=True)
class HumanoidConfig:
    body_radius: float = 0.28
    personal_space: float = 0.75
    max_speed: float = 0.75
    max_turn_rate: float = 1.8
    reach: float = 0.85
    fixed_dt: float = 0.1
    max_steps: int = 12000
    sensor_max_age: int = 0

    def __post_init__(self) -> None:
        for name in ("body_radius", "max_speed", "max_turn_rate", "reach", "fixed_dt"):
            if _finite(getattr(self, name), name) <= 0:
                raise ValueError(name + " must be positive")
        if not 0 <= self.personal_space <= 5:
            raise ValueError("personal_space must be in [0, 5]")
        if isinstance(self.max_steps, bool) or not isinstance(self.max_steps, int) or self.max_steps < 1:
            raise ValueError("max_steps must be a positive integer")
        if isinstance(self.sensor_max_age, bool) or not isinstance(self.sensor_max_age, int) or self.sensor_max_age < 0:
            raise ValueError("sensor_max_age must be a non-negative integer")


@dataclass
class Room:
    name: str
    x0: float
    y0: float
    x1: float
    y1: float

    def __post_init__(self) -> None:
        if not self.name or not all(math.isfinite(v) for v in (self.x0, self.y0, self.x1, self.y1)):
            raise ValueError("room requires a name and finite bounds")
        if self.x1 <= self.x0 or self.y1 <= self.y0:
            raise ValueError("room bounds must have positive area")


@dataclass
class Furniture:
    name: str
    x: float
    y: float
    radius: float

    def __post_init__(self) -> None:
        self.x, self.y, self.radius = (_finite(self.x, "furniture coordinate"),
                                       _finite(self.y, "furniture coordinate"),
                                       _finite(self.radius, "furniture radius"))
        if not self.name or self.radius <= 0:
            raise ValueError("furniture needs a name and positive radius")


@dataclass
class HouseholdObject:
    name: str
    x: float
    y: float
    portable: bool = True
    held_by_robot: bool = False
    target: Optional[Tuple[float, float]] = None

    def __post_init__(self) -> None:
        self.x, self.y = _finite(self.x, "object x"), _finite(self.y, "object y")
        if not self.name:
            raise ValueError("object name must not be empty")
        if self.target is not None:
            self.target = (_finite(self.target[0], "target x"), _finite(self.target[1], "target y"))


@dataclass
class SimulatedPerson:
    person_id: str
    x: float
    y: float
    vx: float = 0.0
    vy: float = 0.0
    radius: float = 0.25

    def __post_init__(self) -> None:
        for name in ("x", "y", "vx", "vy", "radius"):
            setattr(self, name, _finite(getattr(self, name), name))
        if not self.person_id or self.radius <= 0:
            raise ValueError("person requires an ID and positive radius")


@dataclass(frozen=True)
class DailyTask:
    kind: str
    target: str
    destination: Optional[Tuple[float, float]] = None
    description: str = ""

    def __post_init__(self) -> None:
        if self.kind not in {"navigate", "pick", "place", "wait"}:
            raise ValueError("unsupported task kind")
        if not self.target:
            raise ValueError("task target must not be empty")
        if self.destination is not None:
            if len(self.destination) != 2 or not all(math.isfinite(v) for v in self.destination):
                raise ValueError("destination must contain two finite coordinates")


@dataclass
class HumanoidState:
    x: float
    y: float
    heading: float = 0.0
    balance_margin: float = 1.0
    carrying: Optional[str] = None
    step: int = 0
    energy: float = 1.0


@dataclass(frozen=True)
class DailyLifeReport:
    completed_tasks: Tuple[str, ...]
    failed_tasks: Tuple[str, ...]
    safety_stops: Tuple[str, ...]
    steps: int
    simulated_seconds: float
    path_length: float
    final_digest: str
    event_log: Tuple[str, ...]


class HumanoidDailyLifeSimulator:
    """2-D household world plus a simplified articulated humanoid task model."""

    JOINTS = (
        "pelvis", "torso", "neck", "head",
        "left_shoulder", "left_elbow", "left_wrist",
        "right_shoulder", "right_elbow", "right_wrist",
        "left_hip", "left_knee", "left_ankle",
        "right_hip", "right_knee", "right_ankle",
    )

    def __init__(
        self,
        rooms: Sequence[Room],
        furniture: Sequence[Furniture],
        objects: Sequence[HouseholdObject],
        people: Sequence[SimulatedPerson],
        tasks: Sequence[DailyTask],
        *,
        start: Tuple[float, float] = (1.0, 1.0),
        config: HumanoidConfig = HumanoidConfig(),
        sensor_age_steps: int = 0,
        blocked_objects: Iterable[str] = (),
    ) -> None:
        if not rooms:
            raise ValueError("at least one room is required")
        self.rooms = list(rooms)
        self.furniture = list(furniture)
        self.objects = {o.name: HouseholdObject(**asdict(o)) for o in objects}
        self.people = [SimulatedPerson(**asdict(p)) for p in people]
        if len(self.objects) != len(objects):
            raise ValueError("object names must be unique")
        if len({p.person_id for p in self.people}) != len(self.people):
            raise ValueError("person IDs must be unique")
        self.tasks = list(tasks)
        self.config = config
        self.sensor_age_steps = sensor_age_steps
        self.blocked_objects = set(blocked_objects)
        if sensor_age_steps < 0:
            raise ValueError("sensor_age_steps must be non-negative")
        self.state = HumanoidState(_finite(start[0], "start x"), _finite(start[1], "start y"))
        self._validate_position(self.state.x, self.state.y)
        self._task_index = 0
        self._task_phase = "start"
        self._wait_remaining = 0
        self._sequence = 0
        self._path_length = 0.0
        self._completed: List[str] = []
        self._failed: List[str] = []
        self._stops: List[str] = []
        self._events: List[str] = []
        self.adapter = UniversalEmbodiedAdapter("humanoid_daily_life_sim")

    def _inside_room(self, x: float, y: float) -> bool:
        return any(r.x0 <= x <= r.x1 and r.y0 <= y <= r.y1 for r in self.rooms)

    def _validate_position(self, x: float, y: float) -> None:
        if not self._inside_room(x, y):
            raise ValueError("position must be inside a room")

    def _joint_state(self) -> Dict[str, Tuple[float, float]]:
        # Kinematic proxy only: joint landmarks follow the root pose.
        x, y, h = self.state.x, self.state.y, self.state.heading
        fx, fy = math.cos(h), math.sin(h)
        sx, sy = -fy, fx
        points = {
            "pelvis": (x, y), "torso": (x, y + 0.42), "neck": (x, y + 0.72),
            "head": (x, y + 0.88),
            "left_shoulder": (x + sx * 0.22, y + 0.58),
            "right_shoulder": (x - sx * 0.22, y + 0.58),
            "left_elbow": (x + sx * 0.42 + fx * 0.12, y + 0.42),
            "right_elbow": (x - sx * 0.42 + fx * 0.12, y + 0.42),
            "left_wrist": (x + sx * 0.50 + fx * 0.28, y + 0.30),
            "right_wrist": (x - sx * 0.50 + fx * 0.28, y + 0.30),
            "left_hip": (x + sx * 0.14, y - 0.05),
            "right_hip": (x - sx * 0.14, y - 0.05),
            "left_knee": (x + sx * 0.14, y - 0.42),
            "right_knee": (x - sx * 0.14, y - 0.42),
            "left_ankle": (x + sx * 0.14, y - 0.78),
            "right_ankle": (x - sx * 0.14, y - 0.78),
        }
        return points

    def _observation(self) -> Dict[str, object]:
        nearest_people = sorted(
            (round(_distance((self.state.x, self.state.y), (p.x, p.y)), 4), p.person_id)
            for p in self.people
        )
        nearest_furniture = sorted(
            (round(_distance((self.state.x, self.state.y), (f.x, f.y)), 4), f.name)
            for f in self.furniture
        )
        return {
            "pose": [round(self.state.x, 4), round(self.state.y, 4), round(self.state.heading, 4)],
            "joints": {k: [round(v[0], 4), round(v[1], 4)] for k, v in self._joint_state().items()},
            "balance_margin": round(self.state.balance_margin, 4),
            "energy": round(self.state.energy, 4),
            "carrying": self.state.carrying,
            "nearest_people": nearest_people[:4],
            "nearest_furniture": nearest_furniture[:8],
            "task_index": self._task_index,
            "task_phase": self._task_phase,
            "sensor_age_steps": self.sensor_age_steps,
        }

    def _safety_reason(self) -> Optional[str]:
        if self.sensor_age_steps > self.config.sensor_max_age:
            return "stale_perception"
        if self.state.energy <= 0.05:
            return "energy_reserve"
        if self.state.balance_margin < 0.15:
            return "balance_margin_low"
        for p in self.people:
            d = _distance((self.state.x, self.state.y), (p.x, p.y))
            if d < self.config.personal_space + p.radius:
                return "personal_space_intrusion:" + p.person_id
        for f in self.furniture:
            if _distance((self.state.x, self.state.y), (f.x, f.y)) < self.config.body_radius + f.radius:
                return "furniture_clearance:" + f.name
        return None

    def _move_toward(self, goal: Tuple[float, float]) -> bool:
        dx, dy = goal[0] - self.state.x, goal[1] - self.state.y
        distance = math.hypot(dx, dy)
        if distance <= 0.12:
            return True
        desired = math.atan2(dy, dx)
        delta = (desired - self.state.heading + math.pi) % (2 * math.pi) - math.pi
        turn = max(-self.config.max_turn_rate * self.config.fixed_dt,
                   min(self.config.max_turn_rate * self.config.fixed_dt, delta))
        self.state.heading = (self.state.heading + turn + math.pi) % (2 * math.pi) - math.pi
        if abs(delta) > 0.45:
            self.state.energy = max(0.0, self.state.energy - 0.000015)
            return False
        step = min(distance, self.config.max_speed * self.config.fixed_dt)
        nx = self.state.x + math.cos(self.state.heading) * step
        ny = self.state.y + math.sin(self.state.heading) * step
        if not self._inside_room(nx, ny):
            self._stops.append("room_boundary")
            self._events.append("navigation blocked by room boundary")
            return False
        for f in self.furniture:
            if _distance((nx, ny), (f.x, f.y)) < self.config.body_radius + f.radius + 0.05:
                self._stops.append("furniture_obstacle")
                return False
        for p in self.people:
            if _distance((nx, ny), (p.x, p.y)) < self.config.personal_space + p.radius:
                self._stops.append("human_proximity")
                return False
        self._path_length += step
        self.state.x, self.state.y = nx, ny
        self.state.energy = max(0.0, self.state.energy - 0.00004)
        self.state.balance_margin = max(0.2, 1.0 - abs(turn) * 0.25)
        return _distance((self.state.x, self.state.y), goal) <= 0.12

    def _advance_people(self) -> None:
        for p in self.people:
            nx, ny = p.x + p.vx * self.config.fixed_dt, p.y + p.vy * self.config.fixed_dt
            if self._inside_room(nx, ny):
                p.x, p.y = nx, ny
            else:
                p.vx, p.vy = -p.vx, -p.vy

    def _task_goal(self, task: DailyTask) -> Optional[Tuple[float, float]]:
        if task.kind == "navigate":
            return task.destination
        if task.kind in {"pick", "place"}:
            obj = self.objects.get(task.target)
            if obj is None:
                return None
            if task.kind == "pick":
                return (obj.x, obj.y)
            return task.destination or obj.target
        return None

    def _finish_task(self, task: DailyTask) -> None:
        self._completed.append(task.kind + ":" + task.target)
        self._events.append("completed " + task.kind + ":" + task.target)
        self._task_index += 1
        self._task_phase = "start"

    def step(self) -> bool:
        """Advance one fixed tick. Returns True once the schedule is complete."""
        if self._task_index >= len(self.tasks) or self.state.step >= self.config.max_steps:
            return True
        self._advance_people()
        reason = self._safety_reason()
        if reason:
            self._stops.append(reason)
            self.state.step += 1
            self.adapter.observe(self._sequence, self._observation())
            self._sequence += 1
            return False

        task = self.tasks[self._task_index]
        self.adapter.observe(self._sequence, self._observation())
        intent = {"task": task.kind, "target": task.target, "phase": self._task_phase}
        decision = self.adapter.decide(intent)
        self.adapter.feedback(decision.decision_id, "accepted")
        self._sequence += 1

        if task.kind == "wait":
            if self._task_phase == "start":
                try:
                    self._wait_remaining = max(1, int(task.target))
                    self._task_phase = "interact"
                except ValueError:
                    self._failed.append("wait:" + task.target)
                    self._task_index += 1
                    self._task_phase = "start"
            else:
                self._wait_remaining -= 1
                if self._wait_remaining <= 0:
                    self._finish_task(task)
        elif task.kind == "navigate":
            if task.destination is None:
                self._failed.append("navigate:" + task.target)
                self._task_index += 1
            elif self._move_toward(task.destination):
                self._finish_task(task)
        elif task.kind == "pick":
            obj = self.objects.get(task.target)
            if obj is None or not obj.portable or task.target in self.blocked_objects:
                self._failed.append("pick:" + task.target)
                self._events.append("could not pick " + task.target)
                self._task_index += 1
            elif self._task_phase == "start":
                goal = self._task_goal(task)
                if goal and self._move_toward(goal):
                    self._task_phase = "interact"
            else:
                if self.state.carrying is None and _distance((self.state.x, self.state.y), (obj.x, obj.y)) <= self.config.reach:
                    obj.held_by_robot = True
                    self.state.carrying = obj.name
                    self._finish_task(task)
                else:
                    self._failed.append("pick:" + task.target)
                    self._task_index += 1
        elif task.kind == "place":
            obj = self.objects.get(task.target)
            goal = self._task_goal(task)
            if obj is None or self.state.carrying != task.target or goal is None:
                self._failed.append("place:" + task.target)
                self._task_index += 1
            elif self._task_phase == "start":
                if self._move_toward(goal):
                    self._task_phase = "interact"
            else:
                obj.x, obj.y = goal
                obj.held_by_robot = False
                self.state.carrying = None
                self._finish_task(task)

        self.state.step += 1
        return self._task_index >= len(self.tasks) or self.state.step >= self.config.max_steps

    def run(self) -> DailyLifeReport:
        while self.state.step < self.config.max_steps and self._task_index < len(self.tasks):
            self.step()
            # A persistent fail-closed stop is recorded and terminates this run.
            if self._stops and (
                self._stops[-1] in {
                    "stale_perception", "energy_reserve", "balance_margin_low",
                    "furniture_obstacle", "room_boundary", "human_proximity",
                }
                or self._stops[-1].startswith("furniture_clearance:")
                or self._stops[-1].startswith("personal_space_intrusion:")
            ):
                break
        digest = self.digest()
        return DailyLifeReport(
            completed_tasks=tuple(self._completed),
            failed_tasks=tuple(self._failed),
            safety_stops=tuple(self._stops),
            steps=self.state.step,
            simulated_seconds=round(self.state.step * self.config.fixed_dt, 4),
            path_length=round(self._path_length, 5),
            final_digest=digest,
            event_log=tuple(self._events),
        )

    def digest(self) -> str:
        payload = {
            "state": asdict(self.state),
            "objects": {k: asdict(v) for k, v in sorted(self.objects.items())},
            "people": [asdict(p) for p in sorted(self.people, key=lambda p: p.person_id)],
            "task_index": self._task_index,
            "task_phase": self._task_phase,
            "completed": self._completed,
            "failed": self._failed,
            "stops": self._stops,
            "events": self._events,
        }
        raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def make_daily_household_scenario(*, sensor_age_steps: int = 0,
                                  blocked_objects: Iterable[str] = ()) -> HumanoidDailyLifeSimulator:
    """Create a compact apartment day with routine object-handling tasks."""
    rooms = [
        Room("living_room", 0.0, 0.0, 6.0, 5.0),
        Room("kitchen", 6.0, 0.0, 11.0, 5.0),
        Room("hallway", 4.5, 5.0, 6.5, 9.0),
        Room("bedroom", 0.0, 5.0, 4.5, 9.0),
    ]
    furniture = [
        Furniture("sofa", 2.0, 2.0, 0.75),
        Furniture("dining_table", 8.4, 2.0, 0.65),
        Furniture("bed", 2.0, 7.0, 0.8),
    ]
    objects = [
        HouseholdObject("book", 3.5, 1.0, target=(2.8, 1.0)),
        HouseholdObject("mug", 8.4, 3.3, target=(7.7, 3.5)),
    ]
    people = [SimulatedPerson("resident", 5.0, 7.5, vx=0.0, vy=-0.025)]
    tasks = [
        DailyTask("navigate", "kitchen", (7.0, 4.0), "go to kitchen"),
        DailyTask("pick", "mug", description="pick up mug"),
        DailyTask("place", "mug", (7.7, 3.5), "place mug on counter"),
        DailyTask("navigate", "living_room", (3.2, 1.0), "go to living room"),
        DailyTask("pick", "book", description="pick up book"),
        DailyTask("place", "book", (2.8, 1.0), "put book on shelf"),
        DailyTask("wait", "3", description="wait briefly"),
        DailyTask("navigate", "bedroom", (3.5, 8.0), "return to bedroom"),
    ]
    return HumanoidDailyLifeSimulator(
        rooms, furniture, objects, people, tasks,
        start=(5.5, 1.0), sensor_age_steps=sensor_age_steps,
        blocked_objects=blocked_objects,
    )

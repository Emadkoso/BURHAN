"""Deterministic continuous 2-D differential-drive ground-robot simulator.

This is an offline software test environment. It has no hardware, networking,
ROS/PX4, actuator, or real-time integration. The host safety gate owns command
acceptance; SENTIENCE receives observations and returns descriptive intents.
The simplified dynamics are not a validated physical model.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import hashlib
import json
import math
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from sentience.embodied import UniversalEmbodiedAdapter

_EPS = 1e-12


def _finite(value: float, name: str) -> float:
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"{name} must be finite")
    return result


@dataclass
class CircularObstacle:
    obstacle_id: str
    x: float
    y: float
    radius: float
    vx: float = 0.0
    vy: float = 0.0

    def __post_init__(self) -> None:
        if not isinstance(self.obstacle_id, str) or not self.obstacle_id:
            raise ValueError("obstacle_id must be non-empty")
        self.x = _finite(self.x, "obstacle x")
        self.y = _finite(self.y, "obstacle y")
        self.radius = _finite(self.radius, "obstacle radius")
        self.vx = _finite(self.vx, "obstacle vx")
        self.vy = _finite(self.vy, "obstacle vy")
        if self.radius <= 0:
            raise ValueError("obstacle radius must be positive")


@dataclass(frozen=True)
class RobotConfig:
    radius: float = 0.22
    wheel_base: float = 0.38
    max_wheel_speed: float = 0.8
    max_wheel_acceleration: float = 1.2
    lidar_range: float = 6.0
    lidar_rays: int = 72
    fixed_dt: float = 0.05
    max_substeps: int = 40
    battery_capacity_wh: float = 80.0
    idle_power_w: float = 3.0
    motion_power_w: float = 18.0

    def __post_init__(self) -> None:
        positive = ("radius", "wheel_base", "max_wheel_speed",
                    "max_wheel_acceleration", "lidar_range", "fixed_dt",
                    "battery_capacity_wh")
        for name in positive:
            value = _finite(getattr(self, name), name)
            if value <= 0:
                raise ValueError(f"{name} must be positive")
        if isinstance(self.lidar_rays, bool) or not isinstance(self.lidar_rays, int) or self.lidar_rays < 8:
            raise ValueError("lidar_rays must be an integer >= 8")
        if isinstance(self.max_substeps, bool) or not isinstance(self.max_substeps, int) or self.max_substeps < 1:
            raise ValueError("max_substeps must be a positive integer")
        _finite(self.idle_power_w, "idle_power_w")
        _finite(self.motion_power_w, "motion_power_w")
        if self.idle_power_w < 0 or self.motion_power_w < 0:
            raise ValueError("power coefficients cannot be negative")


@dataclass(frozen=True)
class SafetyPolicy:
    max_sensor_age_steps: int = 0
    min_battery_fraction: float = 0.12
    stop_distance: float = 0.42
    min_valid_lidar_fraction: float = 0.75

    def __post_init__(self) -> None:
        if (isinstance(self.max_sensor_age_steps, bool)
                or not isinstance(self.max_sensor_age_steps, int)
                or self.max_sensor_age_steps < 0):
            raise ValueError("max_sensor_age_steps must be a non-negative integer")
        if not 0.0 <= self.min_battery_fraction < 1.0:
            raise ValueError("min_battery_fraction must be in [0, 1)")
        if self.stop_distance < 0 or not math.isfinite(self.stop_distance):
            raise ValueError("stop_distance must be finite and non-negative")
        if not 0.0 < self.min_valid_lidar_fraction <= 1.0:
            raise ValueError("min_valid_lidar_fraction must be in (0, 1]")


@dataclass
class RobotState:
    x: float
    y: float
    heading: float = 0.0
    left_speed: float = 0.0
    right_speed: float = 0.0
    battery_wh: Optional[float] = None
    step_index: int = 0


@dataclass(frozen=True)
class SensorFrame:
    sequence: int
    x: float
    y: float
    heading: float
    lidar_ranges: Tuple[Optional[float], ...]
    battery_fraction: float
    age_steps: int = 0


@dataclass(frozen=True)
class StepResult:
    sequence: int
    requested_wheel_speeds: Tuple[float, float]
    applied_wheel_speeds: Tuple[float, float]
    safety_reasons: Tuple[str, ...]
    collision: Optional[str]
    state: Mapping[str, Any]
    sensor: SensorFrame


class ContinuousGroundRobotSimulator:
    """Fixed-step differential-drive host with deterministic sensor simulation."""

    def __init__(
        self,
        width: float,
        height: float,
        *,
        config: RobotConfig = RobotConfig(),
        policy: SafetyPolicy = SafetyPolicy(),
        start: Tuple[float, float, float] = (1.0, 1.0, 0.0),
        obstacles: Iterable[CircularObstacle] = (),
    ) -> None:
        self.width = _finite(width, "width")
        self.height = _finite(height, "height")
        if self.width <= 0 or self.height <= 0:
            raise ValueError("world dimensions must be positive")
        self.config = config
        self.policy = policy
        x, y, heading = (_finite(v, "start coordinate") for v in start)
        self._check_bounds(x, y)
        self.obstacles = [CircularObstacle(**asdict(o)) for o in obstacles]
        ids = [o.obstacle_id for o in self.obstacles]
        if len(ids) != len(set(ids)):
            raise ValueError("obstacle IDs must be unique")
        self.state = RobotState(x, y, self._wrap_angle(heading),
                                battery_wh=config.battery_capacity_wh)
        self._assert_clearance(x, y)
        self._last_sensor: Optional[SensorFrame] = None
        self._observation_sequence = 0
        self.adapter = UniversalEmbodiedAdapter("continuous_ground_robot_sim")

    @staticmethod
    def _wrap_angle(angle: float) -> float:
        return (angle + math.pi) % (2.0 * math.pi) - math.pi

    def _check_bounds(self, x: float, y: float) -> None:
        r = self.config.radius
        if not (r <= x <= self.width - r and r <= y <= self.height - r):
            raise ValueError("robot center must remain inside radius-adjusted world bounds")

    def _assert_clearance(self, x: float, y: float) -> None:
        for obstacle in self.obstacles:
            if not (obstacle.radius <= obstacle.x <= self.width - obstacle.radius
                    and obstacle.radius <= obstacle.y <= self.height - obstacle.radius):
                raise ValueError(f"obstacle {obstacle.obstacle_id} is outside world bounds")
            if math.hypot(x - obstacle.x, y - obstacle.y) <= self.config.radius + obstacle.radius:
                raise ValueError(f"initial robot overlaps obstacle {obstacle.obstacle_id}")
            obstacle_step = math.hypot(obstacle.vx, obstacle.vy) * self.config.fixed_dt
            if obstacle_step > self.config.max_substeps * self.config.radius * 0.25:
                raise ValueError(f"obstacle {obstacle.obstacle_id} exceeds simulation resolution")

    @staticmethod
    def _point_segment_distance(
        px: float, py: float, ax: float, ay: float, bx: float, by: float
    ) -> float:
        dx, dy = bx - ax, by - ay
        denom = dx * dx + dy * dy
        if denom <= _EPS:
            return math.hypot(px - ax, py - ay)
        t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / denom))
        return math.hypot(px - (ax + t * dx), py - (ay + t * dy))

    def _advance_obstacles(self, dt: float) -> None:
        for obstacle in self.obstacles:
            obstacle.x += obstacle.vx * dt
            obstacle.y += obstacle.vy * dt
            r = obstacle.radius
            if obstacle.x < r or obstacle.x > self.width - r:
                obstacle.x = min(max(obstacle.x, r), self.width - r)
                obstacle.vx *= -1.0
            if obstacle.y < r or obstacle.y > self.height - r:
                obstacle.y = min(max(obstacle.y, r), self.height - r)
                obstacle.vy *= -1.0

    def _collision_at(self, ax: float, ay: float, bx: float, by: float) -> Optional[str]:
        r = self.config.radius
        if bx < r or bx > self.width - r or by < r or by > self.height - r:
            return "world_boundary"
        for obstacle in self.obstacles:
            distance = self._point_segment_distance(obstacle.x, obstacle.y, ax, ay, bx, by)
            if distance <= r + obstacle.radius:
                return obstacle.obstacle_id
        return None

    def _ray_circle(self, ox: float, oy: float, dx: float, dy: float,
                    obstacle: CircularObstacle) -> Optional[float]:
        rx, ry = obstacle.x - ox, obstacle.y - oy
        projection = rx * dx + ry * dy
        discriminant = projection * projection - (rx * rx + ry * ry - obstacle.radius ** 2)
        if discriminant < 0:
            return None
        near = projection - math.sqrt(max(0.0, discriminant))
        far = projection + math.sqrt(max(0.0, discriminant))
        hit = near if near >= 0 else far
        if hit < 0 or hit > self.config.lidar_range:
            return None
        return hit

    def _ray_boundary(self, ox: float, oy: float, dx: float, dy: float) -> float:
        candidates: List[float] = []
        if dx > _EPS:
            candidates.append((self.width - ox) / dx)
        elif dx < -_EPS:
            candidates.append((0.0 - ox) / dx)
        if dy > _EPS:
            candidates.append((self.height - oy) / dy)
        elif dy < -_EPS:
            candidates.append((0.0 - oy) / dy)
        positive = [v for v in candidates if v >= 0]
        return min(positive) if positive else self.config.lidar_range

    def observe(self, *, age_steps: int = 0,
                dropped_beams: Sequence[int] = ()) -> SensorFrame:
        if isinstance(age_steps, bool) or not isinstance(age_steps, int) or age_steps < 0:
            raise ValueError("age_steps must be a non-negative integer")
        dropped = set(dropped_beams)
        if any(isinstance(i, bool) or not isinstance(i, int)
               or i < 0 or i >= self.config.lidar_rays for i in dropped):
            raise ValueError("dropped beam index outside lidar array")
        s = self.state
        ranges: List[Optional[float]] = []
        for i in range(self.config.lidar_rays):
            if i in dropped:
                ranges.append(None)
                continue
            angle = s.heading + (2.0 * math.pi * i / self.config.lidar_rays)
            dx, dy = math.cos(angle), math.sin(angle)
            nearest = min(self.config.lidar_range,
                          self._ray_boundary(s.x, s.y, dx, dy))
            for obstacle in self.obstacles:
                hit = self._ray_circle(s.x, s.y, dx, dy, obstacle)
                if hit is not None:
                    nearest = min(nearest, hit)
            ranges.append(round(nearest, 6))
        frame = SensorFrame(
            sequence=self._observation_sequence,
            x=round(s.x, 6), y=round(s.y, 6),
            heading=round(s.heading, 6), lidar_ranges=tuple(ranges),
            battery_fraction=max(0.0, s.battery_wh or 0.0) / self.config.battery_capacity_wh,
            age_steps=age_steps,
        )
        self._last_sensor = frame
        self._observation_sequence += 1
        self.adapter.observe(frame.sequence, self._sensor_payload(frame))
        return frame

    @staticmethod
    def _sensor_payload(frame: SensorFrame) -> Dict[str, Any]:
        return {
            "sequence": frame.sequence,
            "pose": [frame.x, frame.y, frame.heading],
            "lidar_ranges": list(frame.lidar_ranges),
            "battery_fraction": frame.battery_fraction,
            "age_steps": frame.age_steps,
        }

    def _safety_gate(self, requested: Tuple[float, float]) -> Tuple[Tuple[float, float], Tuple[str, ...]]:
        reasons: List[str] = []
        sensor = self._last_sensor
        if sensor is None:
            reasons.append("no_sensor_frame")
        else:
            if sensor.age_steps > self.policy.max_sensor_age_steps:
                reasons.append("stale_sensor_frame")
            valid = [v for v in sensor.lidar_ranges if v is not None]
            required = math.ceil(self.config.lidar_rays * self.policy.min_valid_lidar_fraction)
            if len(valid) < required:
                reasons.append("insufficient_lidar_coverage")
            elif min(valid) <= self.policy.stop_distance:
                reasons.append("obstacle_within_stop_distance")
        battery_fraction = (self.state.battery_wh or 0.0) / self.config.battery_capacity_wh
        if battery_fraction <= self.policy.min_battery_fraction:
            reasons.append("battery_reserve_reached")
        obstacle_speed = max(
            (math.hypot(item.vx, item.vy) for item in self.obstacles),
            default=0.0,
        )
        maximum_speed = max(
            abs(requested[0]), abs(requested[1]),
            abs(self.state.left_speed), abs(self.state.right_speed),
            obstacle_speed,
        )
        required_substeps = math.ceil(
            maximum_speed * self.config.fixed_dt / (self.config.radius * 0.25)
        )
        if required_substeps > self.config.max_substeps:
            reasons.append("integration_resolution_exceeded")
        if reasons:
            return (0.0, 0.0), tuple(reasons)
        return requested, ()

    def step(self, left_wheel_speed: float, right_wheel_speed: float, *,
             age_steps: int = 0, dropped_beams: Sequence[int] = ()) -> StepResult:
        requested = (_finite(left_wheel_speed, "left_wheel_speed"),
                     _finite(right_wheel_speed, "right_wheel_speed"))
        limit = self.config.max_wheel_speed
        if any(abs(v) > limit for v in requested):
            raise ValueError("requested wheel speed exceeds configured limit")
        # Each command is gated against a fresh host observation.
        self.observe(age_steps=age_steps, dropped_beams=dropped_beams)
        applied, reasons = self._safety_gate(requested)
        cfg, state = self.config, self.state
        dt = cfg.fixed_dt
        max_delta = cfg.max_wheel_acceleration * dt
        target_l, target_r = applied
        if reasons:
            # Host safety stops are immediate; acceleration limits apply only
            # to ordinary commanded motion, never to a fail-closed stop.
            state.left_speed = 0.0
            state.right_speed = 0.0
        else:
            state.left_speed += max(-max_delta, min(max_delta, target_l - state.left_speed))
            state.right_speed += max(-max_delta, min(max_delta, target_r - state.right_speed))
        v = (state.left_speed + state.right_speed) * 0.5
        omega = (state.right_speed - state.left_speed) / cfg.wheel_base
        max_substep_distance = cfg.radius * 0.25
        obstacle_speed = max(
            (math.hypot(item.vx, item.vy) for item in self.obstacles),
            default=0.0,
        )
        substeps = max(1, int(math.ceil(
            max(abs(v), obstacle_speed) * dt / max(max_substep_distance, _EPS)
        )))
        if substeps > cfg.max_substeps:
            raise RuntimeError("integration resolution limit exceeded after host safety gate")
        sub_dt = dt / substeps
        collision: Optional[str] = None
        for _ in range(substeps):
            self._advance_obstacles(sub_dt)
            mid_heading = state.heading + omega * sub_dt * 0.5
            nx = state.x + v * math.cos(mid_heading) * sub_dt
            ny = state.y + v * math.sin(mid_heading) * sub_dt
            collision = self._collision_at(state.x, state.y, nx, ny)
            if collision:
                state.left_speed = 0.0
                state.right_speed = 0.0
                break
            state.x, state.y = nx, ny
            state.heading = self._wrap_angle(state.heading + omega * sub_dt)
        state.step_index += 1
        energy_wh = (cfg.idle_power_w + cfg.motion_power_w *
                     (abs(state.left_speed) + abs(state.right_speed)) * 0.5) * dt / 3600.0
        state.battery_wh = max(0.0, (state.battery_wh or 0.0) - energy_wh)
        sensor = self.observe()
        snapshot = {
            "x": round(state.x, 6), "y": round(state.y, 6),
            "heading": round(state.heading, 6),
            "left_speed": round(state.left_speed, 6),
            "right_speed": round(state.right_speed, 6),
            "battery_wh": round(state.battery_wh or 0.0, 6),
            "collision": collision,
        }
        return StepResult(
            sequence=state.step_index,
            requested_wheel_speeds=requested,
            applied_wheel_speeds=applied,
            safety_reasons=reasons,
            collision=collision,
            state=snapshot,
            sensor=sensor,
        )

    def state_digest(self) -> str:
        """Stable digest of world and robot state for deterministic replay checks."""
        payload = {
            "world": [self.width, self.height],
            "robot": asdict(self.state),
            "obstacles": [asdict(o) for o in sorted(self.obstacles, key=lambda item: item.obstacle_id)],
        }
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
        return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def replay_commands(
    commands: Iterable[Tuple[float, float]],
    *,
    width: float = 12.0,
    height: float = 8.0,
    start: Tuple[float, float, float] = (1.0, 1.0, 0.0),
    obstacles: Iterable[CircularObstacle] = (),
    config: RobotConfig = RobotConfig(),
    policy: SafetyPolicy = SafetyPolicy(),
) -> List[Dict[str, Any]]:
    """Replay fixed wheel-speed commands and return deterministic state records."""
    sim = ContinuousGroundRobotSimulator(
        width, height, config=config, policy=policy, start=start, obstacles=obstacles
    )
    records: List[Dict[str, Any]] = []
    sim.observe()
    for left, right in commands:
        result = sim.step(left, right)
        records.append({
            "sequence": result.sequence,
            "state": dict(result.state),
            "safety_reasons": result.safety_reasons,
            "collision": result.collision,
            "digest": sim.state_digest(),
        })
    return records

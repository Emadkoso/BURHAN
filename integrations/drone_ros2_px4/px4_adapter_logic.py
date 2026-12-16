"""Pure, ROS-independent PX4 adapter math and telemetry guards.

PX4 ObstacleDistance distances are centimetres; angle_offset/increment are radians.
These helpers validate message interpretation only; they do not certify navigation.
"""
from __future__ import annotations

import math
from typing import Iterable, Optional, Tuple


def telemetry_is_fresh(received_at: Optional[float], now: float, timeout_s: float) -> bool:
    """Fail closed for missing, non-finite, future-dated or stale monotonic timestamps."""
    values = (now, timeout_s)
    if received_at is None or not all(math.isfinite(float(v)) for v in values):
        return False
    stamp = float(received_at)
    timeout = float(timeout_s)
    if not math.isfinite(stamp) or timeout <= 0.0:
        return False
    age = float(now) - stamp
    return 0.0 <= age <= timeout


def obstacle_distance_sectors_to_body_xy(
    distances_cm: Iterable[int],
    angle_offset_rad: float,
    increment_rad: float,
    min_distance_m: float = 0.25,
    max_distance_m: float = 35.0,
    invalid_sentinel: int = 65535,
) -> list[Tuple[float, float]]:
    """Convert valid PX4 polar sectors into body-frame x/y metres."""
    offset = float(angle_offset_rad)
    increment = float(increment_rad)
    if not math.isfinite(offset) or not math.isfinite(increment):
        return []
    if increment == 0.0 or min_distance_m < 0.0 or max_distance_m <= min_distance_m:
        return []
    points = []
    for index, raw in enumerate(distances_cm):
        try:
            raw_value = int(raw)
        except (TypeError, ValueError, OverflowError):
            continue
        if raw_value == invalid_sentinel or raw_value <= 0:
            continue
        distance_m = raw_value / 100.0
        if not math.isfinite(distance_m) or not min_distance_m < distance_m <= max_distance_m:
            continue
        angle = offset + index * increment
        points.append((distance_m * math.cos(angle), distance_m * math.sin(angle)))
    return points


def body_xy_to_ned_xy(body_x: float, body_y: float, heading_rad: float) -> Tuple[float, float]:
    """Rotate horizontal body-frame vector into N/E using PX4 heading radians."""
    x, y, heading = float(body_x), float(body_y), float(heading_rad)
    if not all(math.isfinite(v) for v in (x, y, heading)):
        raise ValueError("body vector and heading must be finite")
    north = x * math.cos(heading) - y * math.sin(heading)
    east = x * math.sin(heading) + y * math.cos(heading)
    return north, east


def altitude_up_to_px4_down(altitude_up_m: float) -> float:
    """PX4 NED down coordinate is the negative of altitude-up."""
    altitude = float(altitude_up_m)
    if not math.isfinite(altitude):
        raise ValueError("altitude must be finite")
    return -altitude

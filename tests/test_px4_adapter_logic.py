import math
import pytest

from integrations.drone_ros2_px4.px4_adapter_logic import (
    altitude_up_to_px4_down,
    body_xy_to_ned_xy,
    obstacle_distance_sectors_to_body_xy,
    telemetry_is_fresh,
)


def test_telemetry_guard_fails_closed_for_missing_stale_future_and_invalid():
    assert not telemetry_is_fresh(None, 10.0, 0.5)
    assert not telemetry_is_fresh(9.0, 10.0, 0.5)
    assert not telemetry_is_fresh(10.1, 10.0, 0.5)
    assert not telemetry_is_fresh(9.9, 10.0, 0.0)
    assert not telemetry_is_fresh(float("nan"), 10.0, 0.5)
    assert telemetry_is_fresh(9.5, 10.0, 0.5)


def test_px4_obstacle_sectors_use_centimetres_and_radians():
    pts = obstacle_distance_sectors_to_body_xy(
        [1000, 65535, 2000], angle_offset_rad=0.0, increment_rad=math.pi / 2
    )
    # The 65535 sentinel (sector 1) is dropped, but later sectors keep their
    # own angle: sector 2 is at 2 * 90 degrees, i.e. directly behind.
    assert len(pts) == 2
    assert pts[0] == pytest.approx((10.0, 0.0))
    assert pts[1] == pytest.approx((-20.0, 0.0), abs=1e-9)


def test_invalid_obstacle_values_are_discarded():
    pts = obstacle_distance_sectors_to_body_xy(
        [0, -1, 10, 3501, 65535], 0.0, 0.1, min_distance_m=0.25, max_distance_m=35.0
    )
    assert pts == []


def test_body_to_ned_heading_rotation():
    north, east = body_xy_to_ned_xy(10.0, 0.0, math.pi / 2)
    assert north == pytest.approx(0.0, abs=1e-9)
    assert east == pytest.approx(10.0)


def test_px4_ned_altitude_sign():
    assert altitude_up_to_px4_down(12.0) == -12.0
    assert altitude_up_to_px4_down(0.0) == 0.0

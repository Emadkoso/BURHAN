import math

import pytest

from sentience.ground_robot_sim import (
    CircularObstacle,
    ContinuousGroundRobotSimulator,
    RobotConfig,
    SafetyPolicy,
    replay_commands,
)


def test_differential_drive_forward_and_turn_are_deterministic():
    commands = [(0.35, 0.35)] * 20 + [(0.0, 0.35)] * 10
    a = replay_commands(commands)
    b = replay_commands(commands)
    assert a == b
    assert a[-1]["state"]["x"] > 1.0
    assert abs(a[-1]["state"]["heading"]) > 0.05
    assert len(a[-1]["digest"]) == 64


def test_lidar_detects_circle_and_world_boundary():
    sim = ContinuousGroundRobotSimulator(
        10, 8, start=(2, 2, 0),
        obstacles=[CircularObstacle("barrel", 4, 2, 0.5)],
        config=RobotConfig(lidar_rays=72),
    )
    frame = sim.observe()
    assert frame.lidar_ranges[0] == pytest.approx(1.5, abs=1e-5)
    assert frame.lidar_ranges[36] == pytest.approx(2.0, abs=1e-5)


def test_host_safety_gate_stops_for_near_obstacle():
    sim = ContinuousGroundRobotSimulator(
        8, 8, start=(2, 2, 0),
        obstacles=[CircularObstacle("near", 2.7, 2, 0.2)],
        policy=SafetyPolicy(stop_distance=0.5),
    )
    result = sim.step(0.4, 0.4)
    assert result.applied_wheel_speeds == (0.0, 0.0)
    assert "obstacle_within_stop_distance" in result.safety_reasons


def test_stale_sensor_and_insufficient_coverage_fail_closed():
    stale = ContinuousGroundRobotSimulator(
        8, 8, start=(2, 2, 0),
        policy=SafetyPolicy(max_sensor_age_steps=0),
    )
    result = stale.step(0.3, 0.3, age_steps=1)
    assert result.applied_wheel_speeds == (0.0, 0.0)
    assert "stale_sensor_frame" in result.safety_reasons

    blind = ContinuousGroundRobotSimulator(
        8, 8, start=(2, 2, 0),
        policy=SafetyPolicy(min_valid_lidar_fraction=0.9),
    )
    result = blind.step(0.3, 0.3, dropped_beams=tuple(range(10)))
    assert result.applied_wheel_speeds == (0.0, 0.0)
    assert "insufficient_lidar_coverage" in result.safety_reasons


def test_collision_detection_stops_before_penetrating_obstacle():
    sim = ContinuousGroundRobotSimulator(
        8, 8, start=(2, 3, 0),
        obstacles=[CircularObstacle("wall", 2.8, 3, 0.2)],
        config=RobotConfig(max_wheel_speed=1.0, max_wheel_acceleration=100.0),
        policy=SafetyPolicy(stop_distance=0.0),
    )
    results = [sim.step(1.0, 1.0) for _ in range(12)]
    collision_steps = [r for r in results if r.collision]
    assert collision_steps
    assert collision_steps[0].collision == "wall"
    assert sim.state.left_speed == 0.0
    assert sim.state.right_speed == 0.0
    assert sim.state.x < 2.8


def test_dynamic_obstacle_reflects_at_world_edge():
    sim = ContinuousGroundRobotSimulator(
        5, 5, start=(1, 1, 0),
        obstacles=[CircularObstacle("moving", 4.7, 3, 0.2, vx=1.0)],
    )
    sim.observe()
    for _ in range(4):
        sim.step(0.0, 0.0)
    obstacle = sim.obstacles[0]
    assert obstacle.x <= 4.8
    assert obstacle.vx < 0


def test_battery_reserve_blocks_motion():
    cfg = RobotConfig(battery_capacity_wh=1.0, idle_power_w=0.0, motion_power_w=0.0)
    sim = ContinuousGroundRobotSimulator(
        8, 8, config=cfg, start=(2, 2, 0),
        policy=SafetyPolicy(min_battery_fraction=0.5),
    )
    sim.state.battery_wh = 0.4
    result = sim.step(0.2, 0.2)
    assert result.applied_wheel_speeds == (0.0, 0.0)
    assert "battery_reserve_reached" in result.safety_reasons


def test_invalid_commands_and_geometry_are_rejected():
    sim = ContinuousGroundRobotSimulator(8, 8, start=(2, 2, 0))
    with pytest.raises(ValueError):
        sim.step(float("nan"), 0.2)
    with pytest.raises(ValueError):
        sim.step(2.0, 0.0)
    with pytest.raises(ValueError):
        ContinuousGroundRobotSimulator(
            4, 4, start=(1, 1, 0),
            obstacles=[CircularObstacle("overlap", 1.1, 1, 0.5)],
        )


def test_sensor_frame_is_bound_into_universal_embodied_adapter():
    sim = ContinuousGroundRobotSimulator(8, 8, start=(2, 2, 0))
    frame = sim.observe()
    observation = sim.adapter.latest_observation
    assert observation is not None
    assert observation.sequence == frame.sequence
    assert observation.platform == "continuous_ground_robot_sim"
    assert len(observation.state["lidar_ranges"]) == sim.config.lidar_rays


def test_long_fixed_step_run_remains_finite_and_reproducible():
    commands = []
    for i in range(1200):
        if i % 160 < 100:
            commands.append((0.22, 0.22))
        else:
            commands.append((-0.12, 0.12))
    first = replay_commands(commands, width=30, height=30, start=(15, 15, 0))
    second = replay_commands(commands, width=30, height=30, start=(15, 15, 0))
    assert first == second
    for record in first:
        assert all(math.isfinite(float(v)) for v in record["state"].values()
                   if isinstance(v, (int, float)))


def test_host_safety_stop_is_immediate_even_after_motion():
    sim = ContinuousGroundRobotSimulator(10, 8, start=(2, 2, 0))
    moving = sim.step(0.6, 0.6)
    assert moving.state["left_speed"] > 0
    sim.obstacles.append(CircularObstacle("inserted-nearby", 2.60, 2, 0.2))
    stopped = sim.step(0.6, 0.6)
    assert "obstacle_within_stop_distance" in stopped.safety_reasons
    assert stopped.state["left_speed"] == 0.0
    assert stopped.state["right_speed"] == 0.0


def test_insufficient_integration_resolution_fails_closed():
    sim = ContinuousGroundRobotSimulator(
        8, 8, start=(2, 2, 0),
        config=RobotConfig(max_wheel_speed=3.0, max_substeps=1),
    )
    result = sim.step(3.0, 3.0)
    assert result.applied_wheel_speeds == (0.0, 0.0)
    assert "integration_resolution_exceeded" in result.safety_reasons
    assert result.state["left_speed"] == 0.0

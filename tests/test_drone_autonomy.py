from sentience_drone.simulator import DroneConfig, run_mission


def test_dynamic_tunnel_replan_rtb_zero_collisions():
    r = run_mission("tunnel_collapse", seed=19)
    assert r.reached_target and r.returned_home and r.landed
    assert r.collisions == 0
    assert r.min_obstacle_clearance_m >= 0


def test_spoofed_beacon_rejected_and_mission_completes():
    r = run_mission("spoof", seed=23)
    assert r.spoof_rejected and r.trust_final is not None and r.trust_final < 0.5
    assert r.reached_target and r.returned_home and r.collisions == 0


def test_low_battery_aborts_pursuit_and_lands_with_reserve():
    r = run_mission("low_battery", seed=31, config=DroneConfig(battery_wh=2.0))
    assert r.returned_home and r.landed
    assert not r.reached_target
    assert r.battery_remaining_pct > 0


def test_high_speed_50hz_physics_and_no_collisions():
    r = run_mission("clear_corridor", seed=41)
    assert r.ticks > 0
    assert r.max_speed_mps >= 12.0
    assert r.collisions == 0


def test_deterministic_replay_hashes_match():
    a = run_mission("tunnel_collapse", seed=53)
    b = run_mission("tunnel_collapse", seed=53)
    assert a.trajectory_hash == b.trajectory_hash
    assert a.setpoint_hash == b.setpoint_hash

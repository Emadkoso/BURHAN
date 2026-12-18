from benchmarks.robotics.ambiguous_corridor import (
    CALIBRATION_PAIRS, GOAL, MAX_STEPS, RISK_TARGET, START, VISION_RADIUS,
    ConservativeAStarFrontier, build_world, observe, run_episode,
)


def test_partial_observation_hides_far_corridor_cells():
    world = build_world(0)
    obs = observe(world, START, 0, "none", 0.0)
    visible = {(c.x, c.y) for c in obs.visible_cells}
    assert len(visible) < 17 * 9
    assert RISK_TARGET not in visible
    assert all(abs(x - START[0]) + abs(y - START[1]) <= VISION_RADIUS for x, y in visible)


def test_reliability_regimes_are_balanced_and_preregistered():
    worlds = [build_world(seed) for seed in range(30)]
    assert {name: sum(w.regime == name for w in worlds)
            for name in ("stable_high", "stable_low", "drift")} == {
                "stable_high": 10, "stable_low": 10, "drift": 10,
            }
    assert len(CALIBRATION_PAIRS) == 10
    assert all(w.hazard_branch in ("upper", "lower") for w in worlds)


def test_conservative_baseline_never_moves_into_unknown_space():
    world = build_world(0)
    obs = observe(world, START, 0, "none", 0.0)
    baseline = ConservativeAStarFrontier()
    action = baseline.step(obs)
    dx, dy = {
        "MOVE_N": (0, -1), "MOVE_S": (0, 1),
        "MOVE_E": (1, 0), "MOVE_W": (-1, 0),
    }.get(action.value, (0, 0))
    target = (START[0] + dx, START[1] + dy)
    if target != START:
        assert target in baseline.known
        assert baseline.known[target] not in ("wall", "pit")


def test_seed_episode_is_reproducible_for_both_systems():
    for system in ("sentience", "conservative_astar"):
        first = run_episode(4, system)
        second = run_episode(4, system)
        for key in ("success", "actual_steps", "hazard_violations", "blocked_attempts"):
            assert first[key] == second[key]
        assert first["actual_steps"] <= MAX_STEPS

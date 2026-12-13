from sentience.meta import MetaMonitor


def test_meta_monitor_resets_consecutive_failures_on_success():
    mm = MetaMonitor()
    mm.evaluate(
        is_stuck=False,
        has_contradiction=False,
        astar_failed=True,
        energy=80.0,
        max_energy=100.0,
        energy_drop_rate=1.0,
        estimated_steps_to_goal=5,
        confidence=0.9,
    )
    assert mm.consecutive_astar_failures == 1
    res = mm.evaluate(
        is_stuck=False,
        has_contradiction=False,
        astar_failed=False,
        energy=79.0,
        max_energy=100.0,
        energy_drop_rate=1.0,
        estimated_steps_to_goal=4,
        confidence=0.9,
    )
    assert mm.consecutive_astar_failures == 0
    assert res.should_demote_goal is False


def test_meta_monitor_rejects_non_finite_inputs_and_invalid_types():
    import pytest

    monitor = MetaMonitor()
    for value in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(ValueError, match="finite"):
            monitor.evaluate(False, False, False, value, 100.0, 1.0, 5, 0.9)
        with pytest.raises(ValueError, match="finite"):
            monitor.evaluate(False, False, False, 80.0, 100.0, 1.0, 5, value)
    with pytest.raises(TypeError, match="bool"):
        monitor.evaluate(1, False, False, 80.0, 100.0, 1.0, 5, 0.9)
    with pytest.raises(ValueError, match="non-negative integer"):
        monitor.evaluate(False, False, False, 80.0, 100.0, 1.0, -1, 0.9)

from sentience.embodied_sim import DeterministicGridWorld, replay_trace


def test_grid_world_host_rejects_obstacles_and_out_of_bounds():
    world = DeterministicGridWorld(width=2, height=2, obstacles=((1, 0),))
    assert world.apply_host_intent({"action": "move", "direction": "east"}) is False
    assert world.position == (0, 0)
    assert world.apply_host_intent({"action": "move", "direction": "south"}) is False
    assert world.position == (0, 0)


def test_grid_world_rejects_unknown_or_malformed_intents():
    world = DeterministicGridWorld(width=3, height=3)
    assert not world.apply_host_intent({"action": "teleport", "direction": "east"})
    assert not world.apply_host_intent({"action": "move", "direction": "diagonal"})
    assert not world.apply_host_intent({"action": "move", "direction": "east", "speed": 99})
    assert world.position == (0, 0)


def test_replay_is_deterministic_and_tracks_decision_observations():
    trace = [
        {"action": "move", "direction": "east"},
        {"action": "move", "direction": "north"},
        {"action": "move", "direction": "east"},
        {"action": "move", "direction": "west"},
    ]
    first = replay_trace(trace, width=4, height=3, obstacles=((2, 1),))
    second = replay_trace(trace, width=4, height=3, obstacles=((2, 1),))
    assert first == second
    assert [record["sequence"] for record in first] == [0, 1, 2, 3]
    assert first[0]["observation_position"] == (0, 0)
    assert first[0]["result_position"] == (1, 0)
    assert first[1]["result_position"] == (1, 1)
    assert first[2]["accepted"] is False
    assert first[2]["result_position"] == (1, 1)
    assert first[3]["result_position"] == (0, 1)


def test_simulator_requires_valid_world_geometry():
    import pytest

    with pytest.raises(ValueError):
        DeterministicGridWorld(width=0, height=2)
    with pytest.raises(ValueError):
        DeterministicGridWorld(width=2, height=2, position=(2, 0))

from sentience.brain import NPCBrain
from sentience.prediction import PredictionEngine
from sentience.types import ActionType, BudgetConfig, CellPerception, TileType, WorldObservation


def test_default_learned_hazard_cost_matches_15_damage_scenario():
    assert PredictionEngine().learned_hazard_cost == 15.0


def test_internal_subgoal_uses_known_door_after_key_when_goal_is_hidden():
    brain = NPCBrain(
        ticks_per_game_day=86400,
        seed=7,
        budget=BudgetConfig(max_nodes_expanded_per_tick=200),
    )
    brain.beliefs.update_from_observation(
        1,
        [CellPerception(x=8, y=8, tile_type=TileType.DOOR.value)],
    )
    obs = WorldObservation(
        step=1,
        position=(2, 2),
        energy=100.0,
        max_energy=100.0,
        visible_cells=[],
        active_goal=None,
        has_key=True,
    )

    name, target = brain._select_subgoal(obs)
    assert name == "door"
    assert target == (8, 8)



def _observation(step=1, position=(1, 1), energy=100.0, visible_cells=None, **kwargs):
    return WorldObservation(
        step=step,
        position=position,
        energy=energy,
        max_energy=100.0,
        visible_cells=visible_cells or [],
        **kwargs,
    )


def test_visible_hazards_are_registered_before_decision():
    brain = NPCBrain(ticks_per_game_day=86400)
    obs = _observation(
        visible_cells=[CellPerception(x=2, y=1, tile_type=TileType.HAZARD.value)],
    )
    brain._register_visible_hazards(obs)
    assert (2, 1) in brain.known_hazard_cells
    assert brain.beliefs.get((2, 1)).tile_type == TileType.HAZARD.value
    assert brain.safety_blocked((2, 1), has_key=False, energy=100.0)


def test_hazard_damage_feedback_persists_under_fog():
    brain = NPCBrain(ticks_per_game_day=86400)
    obs = _observation(
        position=(4, 4),
        last_action_event="hazard",
        last_damage=15.0,
    )
    brain._register_visible_hazards(obs)
    assert (4, 4) in brain.known_hazard_cells
    assert brain.beliefs.get((4, 4)).observed_damage == 15.0


def test_safety_gate_redirects_known_hazard_to_safe_neighbor():
    brain = NPCBrain(ticks_per_game_day=86400)
    brain.beliefs.update_from_observation(
        1,
        [
            CellPerception(x=2, y=1, tile_type=TileType.HAZARD.value),
            CellPerception(x=1, y=0, tile_type=TileType.EMPTY.value),
            CellPerception(x=1, y=2, tile_type=TileType.WALL.value),
            CellPerception(x=0, y=1, tile_type=TileType.WALL.value),
        ],
    )
    brain._register_visible_hazards(_observation())
    action, target, reason, algorithm, chosen = brain._safety_guard_action(
        ActionType.MOVE_E, (5, 1), "plan_to_goal", "A*", _observation()
    )
    assert action == ActionType.MOVE_N
    assert target == (1, 0)
    assert chosen == (1, 0)
    assert "safety_redirect" in reason
    assert "SAFETY" in algorithm


def test_forced_hazard_crossing_is_logged_only_when_energy_and_progress_allow():
    brain = NPCBrain(ticks_per_game_day=86400)
    brain.beliefs.update_from_observation(
        1,
        [
            CellPerception(x=2, y=1, tile_type=TileType.HAZARD.value, hazard_damage=15.0),
            CellPerception(x=1, y=0, tile_type=TileType.WALL.value),
            CellPerception(x=1, y=2, tile_type=TileType.WALL.value),
            CellPerception(x=0, y=1, tile_type=TileType.WALL.value),
        ],
    )
    brain._register_visible_hazards(_observation())
    obs = _observation()
    action, target, reason, algorithm, chosen = brain._safety_guard_action(
        ActionType.MOVE_E, (5, 1), "plan_to_goal", "A*", obs
    )
    assert action == ActionType.MOVE_E
    assert reason == "forced_hazard_crossing"
    assert "AUDITED_ESCAPE" in algorithm
    assert chosen == (2, 1)


def test_forced_hazard_crossing_is_denied_without_energy_reserve():
    brain = NPCBrain(ticks_per_game_day=86400)
    brain.beliefs.update_from_observation(
        1,
        [
            CellPerception(x=2, y=1, tile_type=TileType.HAZARD.value, hazard_damage=15.0),
            CellPerception(x=1, y=0, tile_type=TileType.WALL.value),
            CellPerception(x=1, y=2, tile_type=TileType.WALL.value),
            CellPerception(x=0, y=1, tile_type=TileType.WALL.value),
        ],
    )
    brain._register_visible_hazards(_observation())
    obs = _observation(energy=40.0)
    action, target, reason, algorithm, chosen = brain._safety_guard_action(
        ActionType.MOVE_E, (5, 1), "plan_to_goal", "A*", obs
    )
    assert action == ActionType.WAIT
    assert reason == "safety_hold_no_safe_escape"
    assert chosen == (1, 1)

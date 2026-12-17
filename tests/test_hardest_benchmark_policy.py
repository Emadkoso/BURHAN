from sentience.brain import NPCBrain
from sentience.prediction import PredictionEngine
from sentience.types import BudgetConfig, CellPerception, TileType, WorldObservation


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

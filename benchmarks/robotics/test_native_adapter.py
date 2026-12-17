from sentience.native_bridge import NativeNPCBrain
from sentience.types import ActionType, BudgetConfig, CellPerception, WorldObservation


def test_native_brain_ingests_full_grid_and_does_not_step_into_known_wall():
    width = height = 8
    start = (2, 3)
    goal = (5, 3)
    walls = {(0, y) for y in range(height)} | {(7, y) for y in range(height)}
    walls |= {(x, 0) for x in range(width)} | {(x, 7) for x in range(width)}
    walls |= {(3, y) for y in range(1, 6)}  # only crossing is at y=6
    budget = BudgetConfig(
        max_belief_updates_per_tick=width * height,
        max_belief_size=width * height + 8,
        max_nodes_expanded_per_tick=500,
    )
    brain = NativeNPCBrain(seed=17, budget=budget)
    try:
        cells = [
            CellPerception(
                x=x, y=y,
                tile_type="wall" if (x, y) in walls else ("goal" if (x, y) == goal else "empty"),
            )
            for y in range(height) for x in range(width)
        ]
        command = brain.step(WorldObservation(
            step=0, position=start, energy=100, max_energy=100,
            visible_cells=cells, active_goal=goal,
        ))
        stats = brain.get_stats()
        assert stats.belief_cell_count == width * height
        delta = {
            ActionType.MOVE_N: (0, -1),
            ActionType.MOVE_S: (0, 1),
            ActionType.MOVE_E: (1, 0),
            ActionType.MOVE_W: (-1, 0),
        }.get(command.action, (0, 0))
        proposed = (start[0] + delta[0], start[1] + delta[1])
        assert proposed not in walls
        assert proposed != start
    finally:
        del brain

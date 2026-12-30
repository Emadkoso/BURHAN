using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using Sentience.CognitiveAI;
using Sentience.CognitiveAI.Integration;
using Sentience.CognitiveAI.Native;

internal static class Program
{
    private static void Require(bool condition, string message)
    {
        if (!condition)
            throw new InvalidOperationException(message);
    }

    private static WorldObservation Observe(
        int step,
        Coord position,
        float energy,
        List<CellPerception> cells,
        Coord goal)
    {
        return new WorldObservation
        {
            Step = step,
            Position = position,
            Energy = energy,
            MaxEnergy = 100.0f,
            VisibleCells = cells,
            ActiveGoal = goal
        };
    }


    private static TileType QualificationTileAt(int x, int y)
    {
        if (x < -5 || x > 8 || y < -6 || y > 6)
            return TileType.Wall;
        if (x == -5 || x == 8 || y == -6 || y == 6)
            return TileType.Wall;
        if (x == 0 && y != -5)
            return TileType.Wall;
        if (x == 5 && y == 0)
            return TileType.Goal;
        return TileType.Empty;
    }

    private static void CheckTilemapQualificationRoute()
    {
        const int visionRadius = 10;
        const int startX = -4;
        const int startY = 0;
        const int goalX = 5;
        const int goalY = 0;
        const int maxSteps = 64;

        var budget = new BudgetConfig
        {
            MaxNodesExpandedPerTick = 1000,
            MaxBeliefUpdatesPerTick = 500,
            MaxBeliefSize = 2000,
            RePlanInterval = 1
        };
        int barrierOpenings = 0;
        for (int y = -6; y <= 6; y++)
            if (QualificationTileAt(0, y) != TileType.Wall) barrierOpenings++;
        Require(barrierOpenings == 1 && QualificationTileAt(0, -5) == TileType.Empty,
            "The qualification barrier must contain exactly one opening at (0, -5).");

        Require(budget.MaxBeliefUpdatesPerTick >= (2 * visionRadius + 1) * (2 * visionRadius + 1),
            "The belief update budget must cover the full square vision observation.");
        var brain = new NPCBrain(seed: 20261230, maxEnergy: 100.0f, budget: budget);
        var position = new Coord(startX, startY);
        var goal = new Coord(goalX, goalY);
        float energy = 100.0f;
        string lastEvent = "none";
        bool crossedOnlyOpening = false;
        bool reachedGoal = false;

        for (int step = 0; step < maxSteps && !reachedGoal; step++)
        {
            var visible = new List<CellPerception>();
            for (int dx = -visionRadius; dx <= visionRadius; dx++)
            {
                for (int dy = -visionRadius; dy <= visionRadius; dy++)
                {
                    int x = position.X + dx;
                    int y = position.Y + dy;
                    visible.Add(new CellPerception
                    {
                        X = x,
                        Y = y,
                        TileType = QualificationTileAt(x, y)
                    });
                }
            }

            NPCCommand command = brain.Step(new WorldObservation
            {
                Step = step,
                Position = position,
                Energy = energy,
                MaxEnergy = 100.0f,
                VisibleCells = visible,
                LastActionEvent = lastEvent
            });

            if (step == 0)
            {
                int observedWalls = 0;
                foreach (var cell in brain.Beliefs.Cells.Values)
                    if (cell.TileType == TileType.Wall) observedWalls++;
                Require(observedWalls >= 20,
                    "The brain did not ingest the visible wall barrier; check MaxBeliefUpdatesPerTick.");
                BeliefCell goalBelief = brain.Beliefs.Get(goal);
                Require(goalBelief != null && goalBelief.TileType == TileType.Goal,
                    "The brain did not ingest the goal tile within its first observation.");
            }

            Require(command.Target.HasValue,
                "The brain produced no movement target before reaching the goal at step " + step + ".");
            Coord next = command.Target.Value;
            Require(position.ManhattanDistance(next) == 1,
                "The brain produced a non-adjacent target at step " + step + ".");
            Require(QualificationTileAt(next.X, next.Y) != TileType.Wall,
                "The brain planned a collision with a wall at " + next + " on step " + step + ".");

            if (next.X == 0 && next.Y == -5)
                crossedOnlyOpening = true;
            if (QualificationTileAt(next.X, next.Y) == TileType.Goal)
            {
                position = next;
                reachedGoal = true;
                lastEvent = "goal_reached";
            }
            else
            {
                position = next;
                energy -= 1.0f;
                lastEvent = "moved";
            }
        }

        Require(crossedOnlyOpening,
            "The brain reached no route through the only opening at (0, -5).");
        Require(reachedGoal && position == goal,
            "The brain did not reach the goal within " + maxSteps + " steps; final position " + position + ".");
        Console.WriteLine("Managed NPCBrain Tilemap qualification route passed in " + brain.Navigator.ReplansPerEpisode + " replans: perceived walls + goal, used the only opening, no wall collision, reached goal.");
    }

    private static void CheckLowEnergyCacheDiversion()
    {
        var brain = new NPCBrain(seed: 5, maxEnergy: 100.0f);
        var cells = new List<CellPerception>();
        for (int x = 0; x <= 5; x++)
        {
            cells.Add(new CellPerception
            {
                X = x,
                Y = 0,
                TileType = x == 5 ? TileType.Goal : TileType.Empty
            });
        }
        cells.Add(new CellPerception { X = 1, Y = 1, TileType = TileType.Cache });

        var first = brain.Step(Observe(1, new Coord(0, 0), 100.0f, cells, new Coord(5, 0)));
        Require(first.Action == ActionType.MoveE, "Expected goal-directed first move.");

        var lowEnergy = brain.Step(Observe(2, new Coord(1, 0), 60.0f, cells, new Coord(5, 0)));
        Require(lowEnergy.Action == ActionType.MoveS, "Expected diversion to the known cache.");
        Require(lowEnergy.Target.HasValue && lowEnergy.Target.Value == new Coord(1, 1),
            "Expected the cache cell as the next target.");
    }

    private static void CheckNewHazardInvalidatesCachedRoute()
    {
        var brain = new NPCBrain(seed: 6, maxEnergy: 100.0f);
        var safeCells = new List<CellPerception>();
        for (int x = 0; x < 5; x++)
        {
            safeCells.Add(new CellPerception
            {
                X = x,
                Y = 0,
                TileType = x == 4 ? TileType.Goal : TileType.Empty
            });
        }
        var first = brain.Step(Observe(1, new Coord(0, 0), 100.0f, safeCells, new Coord(4, 0)));
        Require(first.Action == ActionType.MoveE, "Expected initial route along the direct corridor.");

        var changedCells = new List<CellPerception>();
        for (int y = 0; y <= 1; y++)
        {
            for (int x = 0; x < 5; x++)
            {
                bool hazard = x == 2 && y == 0;
                changedCells.Add(new CellPerception
                {
                    X = x,
                    Y = y,
                    TileType = hazard
                        ? TileType.Hazard
                        : (x == 4 && y == 0 ? TileType.Goal : TileType.Empty),
                    HazardDamage = hazard ? 45.0f : (float?)null
                });
            }
        }
        var changed = brain.Step(Observe(2, new Coord(1, 0), 100.0f, changedCells, new Coord(4, 0)));
        Require(changed.Action == ActionType.MoveS, "Expected replanning around the new hazard.");
        Require(changed.Target.HasValue && changed.Target.Value == new Coord(1, 1),
            "Expected a safe detour as the next target.");
    }

    private static void CheckPendingDecisionRegistry()
    {
        SentiencePendingDecisionRegistry registry =
            new SentiencePendingDecisionRegistry();
        SentienceDecisionId first = new SentienceDecisionId { high = 91, low = 1 };
        SentienceDecisionId second = new SentienceDecisionId { high = 91, low = 2 };
        Require(registry.RegisterIssued(first, 1), "First pending decision was not registered.");
        Require(registry.RegisterIssued(second, 2), "Second pending decision was not registered.");
        Require(registry.TrySetCancelRequested(first),
            "Pending cancellation did not update registry.");
        Require(registry.TryResolveTerminal(
                    first, SentienceAdapterFeedbackStatus.Completed),
            "Late completion after cancellation was not resolved.");
        Require(!registry.Contains(first), "Completed decision remained pending.");
        Require(!registry.TryResolveTerminal(
                    first, SentienceAdapterFeedbackStatus.Failed),
            "Duplicate terminal feedback resolved an unknown decision.");

        Require(registry.TryResolveAccepted(second),
            "Accepted decision did not update pending registry.");
        Require(registry.TryResolveTerminal(
                    second, SentienceAdapterFeedbackStatus.Interrupted),
            "Interrupted decision did not clear pending registry.");
        Require(registry.Count == 0, "Pending registry did not reach a closed state.");

        SentienceDecisionId destroyOne = new SentienceDecisionId { high = 92, low = 1 };
        Require(registry.RegisterIssued(destroyOne, 3),
            "Shutdown test decision was not registered.");
        SentiencePendingDecision[] unresolved = registry.ResolveAllForShutdown();
        Require(unresolved.Length == 1 &&
                unresolved[0].DecisionId.Equals(destroyOne),
            "Shutdown did not return the unresolved decision.");
        Require(registry.Count == 0, "Shutdown left a decision pending.");
    }

    private static void CheckUniversalAdapterInterop()
    {
        Require(Marshal.SizeOf(typeof(SentienceAdapterConfig)) == 48,
            "Adapter config layout must match the C ABI.");
        Require(Marshal.SizeOf(typeof(SentienceAdapterObservation)) == 88,
            "Adapter observation layout must match the C ABI.");
        Require(Marshal.SizeOf(typeof(SentienceAdapterDecision)) == 96,
            "Adapter decision layout must match the C ABI.");
        Require(Marshal.SizeOf(typeof(SentienceAdapterFeedback)) == 32,
            "Adapter feedback layout must match the C ABI.");

        SentienceBudgetConfig budget = SentienceNative.sentience_default_config();
        SentienceAdapterConfig config =
            SentienceAdapterConfig.Create(42, 100.0f, budget);
        SentienceUniversalAdapter adapter;
        SentienceAdapterStatus status;
        string error;
        Require(SentienceUniversalAdapter.TryCreate(
                config, out adapter, out status, out error),
            "Could not load adapter ABI: " + status + " " + error);

        try
        {
            var world = new SentienceObservationInput
            {
                step = 1,
                energy = 100.0f,
                max_energy = 100.0f
            };
            Require(adapter.Observe(1, world, null, false, default(SentienceDecisionId)) ==
                    SentienceAdapterStatus.Ok,
                "Adapter rejected a valid observation.");

            SentienceAdapterDecision decision;
            Require(adapter.Decide(out decision) == SentienceAdapterStatus.Ok,
                "Adapter failed to return a decision.");
            Require(adapter.RequestCancel(decision.decision_id) == SentienceAdapterStatus.Ok,
                "Adapter failed to register a cancellation request.");
            Require(adapter.ReportFeedback(
                    decision.decision_id,
                    SentienceAdapterFeedbackStatus.Completed) == SentienceAdapterStatus.Ok,
                "Adapter failed to record actual completion after cancellation.");

            byte[] state;
            Require(adapter.Save(out state) == SentienceAdapterStatus.Ok && state.Length > 0,
                "Adapter failed to save cognitive state.");
            SentienceUniversalAdapter restored;
            Require(SentienceUniversalAdapter.TryLoad(state, out restored, out status),
                "Adapter failed to restore state: " + status);
            try
            {
                byte[] restoredState;
                Require(restored.Save(out restoredState) == SentienceAdapterStatus.Ok,
                    "Restored adapter could not be saved.");
                Require(state.Length == restoredState.Length,
                    "Round-trip state size changed.");
                for (int i = 0; i < state.Length; i++)
                    Require(state[i] == restoredState[i], "Round-trip state changed.");
            }
            finally
            {
                restored.Dispose();
            }
        }
        finally
        {
            adapter.Dispose();
        }
    }

    private static void CheckNativeUnavailableFallback()
    {
        SentienceBudgetConfig defaults = SentienceNative.CreateDefaultBudgetConfig();
        Require(defaults.max_nodes_expanded_per_tick == 200 &&
                defaults.max_belief_updates_per_tick == 50 &&
                defaults.max_belief_size == 10000 &&
                defaults.re_plan_interval == 5 &&
                defaults.local_uncertainty_radius == 5 &&
                defaults.lite_mode == 0,
            "Managed fallback budget must match the documented native defaults.");

        SentienceAdapterConfig config = SentienceAdapterConfig.Create(
            1, 100.0f, defaults);
        SentienceUniversalAdapter adapter;
        SentienceAdapterStatus status;
        string error;
        bool created = SentienceUniversalAdapter.TryCreate(
            config, out adapter, out status, out error);
        Require(!created && adapter == null && !string.IsNullOrEmpty(error),
            "Missing native adapter must be reported without creating a fake handle.");
        Console.WriteLine("Missing native adapter fallback check passed.");
    }

    private static void CheckGridBoundaryPerception()
    {
        Coord[] starts =
        {
            new Coord(0, 0), new Coord(1, 0),
            new Coord(0, 1), new Coord(1, 1),
            new Coord(0, 2), new Coord(1, 2)
        };

        for (int i = 0; i < starts.Length; i++)
        {
            Coord start = starts[i];
            var visible = new List<CellPerception>();
            for (int x = start.X - 3; x <= start.X + 3; x++)
            {
                for (int y = start.Y - 3; y <= start.Y + 3; y++)
                {
                    if (x < 0 || y < 0 || x >= 15 || y >= 15) continue;
                    visible.Add(new CellPerception
                    {
                        X = x,
                        Y = y,
                        TileType = (x == 2 && y == 12) ? TileType.Key : TileType.Empty
                    });
                }
            }

            GridBoundaryPerception.AddVisibleBoundaryWalls(
                visible, start.X - 3, start.X + 3, start.Y - 3, start.Y + 3, 15, 15);
            Require(visible.Exists(cell =>
                    cell.X == -1 && cell.Y == start.Y && cell.TileType == TileType.Wall),
                "Missing west boundary wall for demo spawn " + i + ".");

            var brain = new NPCBrain(seed: 100 + i, maxEnergy: 200.0f);
            NPCCommand command = brain.Step(new WorldObservation
            {
                Step = 0,
                Position = start,
                Energy = 200.0f,
                MaxEnergy = 200.0f,
                ActiveGoal = new Coord(2, 12),
                VisibleCells = visible
            });

            if (command.Target.HasValue)
            {
                Coord target = command.Target.Value;
                Require(target.X >= 0 && target.Y >= 0 && target.X < 15 && target.Y < 15,
                    "Demo spawn " + i + " proposed out-of-grid target (" + target.X + "," + target.Y + ").");
            }
        }
        Console.WriteLine("Six-spawn grid-boundary perception check passed.");
    }

    private static void Main(string[] args)
    {
        if (args.Length > 0 && args[0] == "--verify-native-fallback")
        {
            CheckNativeUnavailableFallback();
            return;
        }
        if (args.Length > 0 && args[0] == "--verify-grid-boundaries")
        {
            CheckGridBoundaryPerception();
            return;
        }
        if (args.Length > 0 && args[0] == "--verify-tilemap-qualification-route")
        {
            CheckTilemapQualificationRoute();
            return;
        }
        CheckLowEnergyCacheDiversion();
        CheckNewHazardInvalidatesCachedRoute();
        CheckPendingDecisionRegistry();
        CheckUniversalAdapterInterop();
        Console.WriteLine("Portable Unity core checks passed.");
    }
}

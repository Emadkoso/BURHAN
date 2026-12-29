// Copyright (c) 2026. See repository LICENSE and package notices.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using Sentience.CognitiveAI;
using UnityEngine;
using UnityEngine.AI;

/// <summary>
/// Isolated 32x32 Unity acceptance world: six independent NPCBrain instances,
/// six private key assignments, and six private goal assignments.
/// </summary>
public sealed class BURHANSixKeySixGoalDemo : MonoBehaviour
{
    public const int GridSize = 32;
    public const int AgentCount = 6;
    private const float CognitiveTickSeconds = 0.20f;
    private const float MaxEnergy = 200f;

    private static readonly Vector2Int[] StartCells =
    {
        new Vector2Int(2, 2), new Vector2Int(7, 2), new Vector2Int(12, 2),
        new Vector2Int(17, 2), new Vector2Int(22, 2), new Vector2Int(27, 2)
    };

    private static readonly Vector2Int[] KeyCells =
    {
        new Vector2Int(2, 8), new Vector2Int(7, 8), new Vector2Int(12, 8),
        new Vector2Int(17, 8), new Vector2Int(22, 8), new Vector2Int(27, 8)
    };

    private static readonly Vector2Int[] GoalCells =
    {
        new Vector2Int(2, 28), new Vector2Int(7, 28), new Vector2Int(12, 28),
        new Vector2Int(17, 28), new Vector2Int(22, 28), new Vector2Int(27, 28)
    };

    private readonly HashSet<Vector2Int> _walls = new HashSet<Vector2Int>();
    private readonly List<NpcState> _npcs = new List<NpcState>();
    private readonly List<GameObject> _markers = new List<GameObject>();
    private NavMeshDataInstance _navMeshInstance;
    private float _tickTimer;
    private int _cognitiveTick;
    private int _navMeshSourceCount;
    private int _navMeshVertexCount;
    private bool _navMeshBuilt;
    private bool _allRoutesComplete;

    private sealed class NpcState
    {
        public int Index;
        public NPCBrain Brain;
        public NavMeshAgent Agent;
        public MovementExecutor Movement;
        public Vector2Int GridPosition;
        public Vector2Int AssignedKey;
        public Vector2Int AssignedGoal;
        public Vector3 SpawnPosition;
        public Renderer Renderer;
        public bool HasKey;
        public bool ReachedGoal;
        public string LastEvent = "spawned";
        public string LastCommand = "not_run";
        public string Failure = string.Empty;
        public float Energy = MaxEnergy;
    }

    public int ActiveNpcCount => _npcs.Count;
    public int NpcsWithBrainsCount => Count(n => n.Brain != null);
    public int NpcsWithDistinctBrainsCount => CountDistinctBrains();
    public int NpcsOnNavMeshCount => Count(n => n.Agent != null && n.Agent.enabled && n.Agent.isOnNavMesh);
    public int NpcsWithDecisionsCount => Count(n => n.LastCommand != "not_run");
    public int NpcsThatMovedCount => Count(n => n.Agent != null &&
        Vector3.Distance(n.SpawnPosition, n.Agent.transform.position) > 0.25f);
    public int KeysCollectedCount => Count(n => n.HasKey);
    public int GoalsReachedCount => Count(n => n.ReachedGoal);
    public int CompletedNpcCount => Count(n => n.HasKey && n.ReachedGoal);
    public int KeyMarkerCount => CountMarkers("Key_");
    public int GoalMarkerCount => CountMarkers("Goal_");
    public int CognitiveTickCount => _cognitiveTick;
    public int MapWidth => GridSize;
    public int MapHeight => GridSize;
    public bool NavMeshBuilt => _navMeshBuilt && _navMeshInstance.valid && _navMeshVertexCount > 0;
    public bool AllRoutesComplete => _allRoutesComplete;
    public bool AllKeyAssignmentsUnique => AreUnique(KeyCells);
    public bool AllGoalAssignmentsUnique => AreUnique(GoalCells);
    public bool AllStartPositionsUnique => AreUnique(StartCells);

    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
    private static void Bootstrap()
    {
        if (FindObjectOfType<BURHANSixKeySixGoalDemo>() == null)
            new GameObject("BURHAN Six-Key Six-Goal Acceptance")
                .AddComponent<BURHANSixKeySixGoalDemo>();
    }

    private void Awake()
    {
        string assignmentError;
        if (!TryValidateAssignmentTable(KeyCells, GoalCells, out assignmentError))
        {
            UnityEngine.Debug.LogError("[BURHAN][6x6] Invalid assignment table: " + assignmentError);
            enabled = false;
            return;
        }

        BuildWorld();
        BuildNavMesh();
        _allRoutesComplete = ValidateAllRoutes();
        if (!NavMeshBuilt || !_allRoutesComplete)
        {
            UnityEngine.Debug.LogError("[BURHAN][6x6] NavMesh or route validation failed. built="
                + NavMeshBuilt + "; routesComplete=" + _allRoutesComplete
                + "; sources=" + _navMeshSourceCount + "; vertices=" + _navMeshVertexCount);
            enabled = false;
            return;
        }

        CreateMarkers();
        ConfigureCameraAndLight();
        SpawnNpcs();
        UnityEngine.Debug.Log("[BURHAN][6x6] Ready: map=32x32; NPCs=" + ActiveNpcCount
            + "; keys=" + KeyMarkerCount + "; goals=" + GoalMarkerCount
            + "; completeRoutes=12; assignment=one-to-one.");
    }

    private void OnDestroy()
    {
        if (_navMeshInstance.valid)
            NavMesh.RemoveNavMeshData(_navMeshInstance);
        foreach (GameObject marker in _markers)
            if (marker != null) Destroy(marker);
    }

    private void Update()
    {
        if (!enabled || GoalsReachedCount == AgentCount) return;
        _tickTimer += Time.deltaTime;
        if (_tickTimer < CognitiveTickSeconds) return;
        _tickTimer = 0f;

        var timer = Stopwatch.StartNew();
        for (int i = 0; i < _npcs.Count; i++)
            TickNpc(_npcs[i]);
        timer.Stop();
        _cognitiveTick++;

        if (_cognitiveTick % 25 == 0)
            UnityEngine.Debug.Log("[BURHAN][6x6] progress tick=" + _cognitiveTick
                + "; keys=" + KeysCollectedCount + "/6; goals=" + GoalsReachedCount + "/6"
                + "; moved=" + NpcsThatMovedCount + "/6; decisionBatchMs=" + timer.Elapsed.TotalMilliseconds.ToString("F2"));
    }

    private void BuildWorld()
    {
        // Solid outer boundary and five full-height dividers create six independent lanes.
        for (int i = 0; i < GridSize; i++)
        {
            _walls.Add(new Vector2Int(0, i));
            _walls.Add(new Vector2Int(GridSize - 1, i));
            _walls.Add(new Vector2Int(i, 0));
            _walls.Add(new Vector2Int(i, GridSize - 1));
        }

        for (int divider = 4; divider <= 24; divider += 5)
            for (int y = 1; y < GridSize - 1; y++)
                _walls.Add(new Vector2Int(divider, y));

        // Two staggered cross-lane barriers force each NPC to navigate around obstacles.
        for (int i = 0; i < AgentCount; i++)
        {
            int center = StartCells[i].x;
            int firstGap = center + (i % 2 == 0 ? 1 : -1);
            int secondGap = center + (i % 2 == 0 ? -1 : 1);
            for (int x = center - 1; x <= center + 1; x++)
            {
                if (x != firstGap) _walls.Add(new Vector2Int(x, 15));
                if (x != secondGap) _walls.Add(new Vector2Int(x, 22));
            }
        }
    }

    private void BuildNavMesh()
    {
        var ground = GameObject.CreatePrimitive(PrimitiveType.Cube);
        ground.name = "BURHAN_6x6_Ground";
        ground.transform.position = new Vector3(15.5f, -0.5f, 15.5f);
        ground.transform.localScale = new Vector3(33f, 1f, 33f);
        ground.GetComponent<Renderer>().material.color = new Color(0.17f, 0.21f, 0.26f);

        foreach (Vector2Int cell in _walls)
        {
            var wall = GameObject.CreatePrimitive(PrimitiveType.Cube);
            wall.name = "BURHAN_6x6_Wall_" + cell.x + "_" + cell.y;
            wall.transform.position = new Vector3(cell.x, 0.75f, cell.y);
            wall.transform.localScale = new Vector3(0.95f, 1.5f, 0.95f);
            wall.GetComponent<Renderer>().material.color = new Color(0.55f, 0.23f, 0.20f);
        }

        NavMeshBuildSettings settings = NavMesh.GetSettingsByID(0);
        settings.agentRadius = 0.25f;
        settings.agentClimb = 0.4f;
        var sources = new List<NavMeshBuildSource>();
        var markups = new List<NavMeshBuildMarkup>();
        var bounds = new Bounds(new Vector3(15.5f, 1f, 15.5f), new Vector3(35f, 6f, 35f));
        NavMeshBuilder.CollectSources(bounds, ~0, NavMeshCollectGeometry.RenderMeshes, 0, markups, sources);
        _navMeshSourceCount = sources.Count;
        NavMeshData data = NavMeshBuilder.BuildNavMeshData(settings, sources, bounds, Vector3.zero, Quaternion.identity);
        _navMeshBuilt = data != null;
        if (data != null) _navMeshInstance = NavMesh.AddNavMeshData(data);
        _navMeshVertexCount = NavMesh.CalculateTriangulation().vertices.Length;
    }

    private bool ValidateAllRoutes()
    {
        if (!NavMeshBuilt) return false;
        for (int i = 0; i < AgentCount; i++)
        {
            Vector3 start, key, goal;
            if (!TrySample(StartCells[i], out start) ||
                !TrySample(KeyCells[i], out key) ||
                !TrySample(GoalCells[i], out goal))
                return false;
            if (!HasCompletePath(start, key) || !HasCompletePath(key, goal))
                return false;
        }
        return true;
    }

    private static bool TrySample(Vector2Int cell, out Vector3 position)
    {
        NavMeshHit hit;
        bool sampled = NavMesh.SamplePosition(new Vector3(cell.x, 0f, cell.y), out hit, 0.5f, NavMesh.AllAreas);
        position = sampled ? hit.position : Vector3.zero;
        return sampled;
    }

    private static bool HasCompletePath(Vector3 from, Vector3 to)
    {
        var path = new NavMeshPath();
        return NavMesh.CalculatePath(from, to, NavMesh.AllAreas, path) &&
               path.status == NavMeshPathStatus.PathComplete && path.corners.Length >= 2;
    }

    private void CreateMarkers()
    {
        for (int i = 0; i < AgentCount; i++)
        {
            CreateMarker("Key_" + i, KeyCells[i], new Color(1f, 0.82f, 0.05f), PrimitiveType.Cylinder);
            CreateMarker("Goal_" + i, GoalCells[i], new Color(0.1f, 0.9f, 0.28f), PrimitiveType.Cylinder);
        }
    }

    private void CreateMarker(string label, Vector2Int cell, Color color, PrimitiveType type)
    {
        var marker = GameObject.CreatePrimitive(type);
        marker.name = "BURHAN_6x6_" + label;
        marker.transform.position = new Vector3(cell.x, 0.12f, cell.y);
        marker.transform.localScale = new Vector3(0.55f, 0.25f, 0.55f);
        marker.GetComponent<Renderer>().material.color = color;
        Collider markerCollider = marker.GetComponent<Collider>();
        if (markerCollider != null) Destroy(markerCollider);
        _markers.Add(marker);
    }

    private void ConfigureCameraAndLight()
    {
        Camera camera = Camera.main;
        if (camera == null)
        {
            var cameraObject = new GameObject("Main Camera");
            cameraObject.tag = "MainCamera";
            camera = cameraObject.AddComponent<Camera>();
        }
        camera.transform.position = new Vector3(15.5f, 37f, -9f);
        camera.transform.rotation = Quaternion.Euler(62f, 0f, 0f);
        camera.orthographic = true;
        camera.orthographicSize = 22f;

        if (FindObjectOfType<Light>() == null)
        {
            var lightObject = new GameObject("Directional Light");
            var light = lightObject.AddComponent<Light>();
            light.type = LightType.Directional;
            light.intensity = 1.15f;
            light.transform.rotation = Quaternion.Euler(50f, -30f, 0f);
        }
    }

    private void SpawnNpcs()
    {
        for (int i = 0; i < AgentCount; i++)
        {
            Vector2Int start = StartCells[i];
            var capsule = GameObject.CreatePrimitive(PrimitiveType.Capsule);
            capsule.name = "BURHAN_6x6_NPC_" + i;
            capsule.transform.position = new Vector3(start.x, 0.65f, start.y);
            capsule.GetComponent<Renderer>().material.color =
                Color.HSVToRGB(i / (float)AgentCount, 0.75f, 0.95f);

            NavMeshAgent agent = capsule.AddComponent<NavMeshAgent>();
            agent.radius = 0.25f;
            agent.height = 1.3f;
            agent.speed = 4.6f;
            agent.acceleration = 12f;
            agent.angularSpeed = 720f;
            agent.stoppingDistance = 0.12f;
            agent.obstacleAvoidanceType = ObstacleAvoidanceType.HighQualityObstacleAvoidance;
            agent.autoRepath = true;

            NavMeshHit hit;
            bool sampled = NavMesh.SamplePosition(capsule.transform.position, out hit, 1.5f, NavMesh.AllAreas);
            bool warped = sampled && agent.Warp(hit.position);
            var budget = new BudgetConfig
            {
                MaxBeliefUpdatesPerTick = GridSize * GridSize,
                MaxNodesExpandedPerTick = GridSize * GridSize * 4
            };
            var npc = new NpcState
            {
                Index = i,
                Brain = new NPCBrain(seed: 6000 + i, maxEnergy: MaxEnergy, budget: budget),
                Agent = agent,
                Movement = new MovementExecutor(agent),
                GridPosition = start,
                AssignedKey = KeyCells[i],
                AssignedGoal = GoalCells[i],
                SpawnPosition = capsule.transform.position,
                Renderer = capsule.GetComponent<Renderer>()
            };

            if (!sampled || !warped || !agent.isOnNavMesh)
                UnityEngine.Debug.LogError("[BURHAN][6x6] NPC spawn failed: npc=" + i
                    + "; sampled=" + sampled + "; warped=" + warped + "; onNavMesh=" + agent.isOnNavMesh);
            _npcs.Add(npc);
        }
    }

    private void TickNpc(NpcState npc)
    {
        if (npc.ReachedGoal || npc.Energy <= 0f) return;

        if (npc.Movement.CurrentState == MovementExecutor.State.Moving)
        {
            MovementExecutor.State state = npc.Movement.Tick();
            if (state == MovementExecutor.State.Moving) return;
            if (state == MovementExecutor.State.Arrived)
            {
                npc.GridPosition = MovementExecutor.WorldToGrid(npc.Agent.transform.position);
                npc.LastEvent = "moved";
                npc.Failure = string.Empty;
            }
            else
            {
                npc.LastEvent = "blocked";
                npc.Failure = npc.Movement.FailureReason;
                UnityEngine.Debug.LogError("[BURHAN][6x6] Movement failed: npc=" + npc.Index
                    + "; target=" + npc.Movement.TargetGrid + "; state=" + state
                    + "; reason=" + npc.Failure);
            }
        }

        WorldObservation observation = BuildObservation(npc);
        NPCCommand command = npc.Brain.Step(observation);
        npc.LastCommand = command.Action.ToString();

        if (command.Action == ActionType.Interact)
        {
            if (!npc.HasKey && npc.GridPosition == npc.AssignedKey &&
                IsKeyAssignedToNpc(npc.Index, npc.GridPosition))
            {
                npc.HasKey = true;
                npc.LastEvent = "picked_assigned_key";
                UnityEngine.Debug.Log("[BURHAN][6x6][KEY] npc=" + npc.Index
                    + "; key=" + npc.AssignedKey + "; transform=" + npc.Agent.transform.position.ToString("F3"));
            }
            else if (npc.HasKey && npc.GridPosition == npc.AssignedGoal &&
                     IsGoalAssignedToNpc(npc.Index, npc.GridPosition))
            {
                npc.ReachedGoal = true;
                npc.LastEvent = "reached_assigned_goal";
                npc.Renderer.material.color = Color.green;
                UnityEngine.Debug.Log("[BURHAN][6x6][GOAL] npc=" + npc.Index
                    + "; goal=" + npc.AssignedGoal + "; transform=" + npc.Agent.transform.position.ToString("F3"));
            }
            else
            {
                npc.LastEvent = "rejected_unassigned_interaction";
                UnityEngine.Debug.LogError("[BURHAN][6x6] Rejected interaction: npc=" + npc.Index
                    + "; position=" + npc.GridPosition + "; assignedKey=" + npc.AssignedKey
                    + "; assignedGoal=" + npc.AssignedGoal + "; hasKey=" + npc.HasKey);
            }
            return;
        }

        if (command.Action == ActionType.Wait || !command.Target.HasValue)
        {
            npc.LastEvent = "waiting";
            return;
        }

        Coord next = command.Target.Value;
        if (next.X < 0 || next.Y < 0 || next.X >= GridSize || next.Y >= GridSize)
        {
            npc.LastEvent = "blocked";
            npc.Failure = "target_out_of_bounds:" + next;
            return;
        }
        if (!npc.Agent.isOnNavMesh)
        {
            npc.LastEvent = "blocked";
            npc.Failure = "agent_off_navmesh";
            return;
        }

        var targetGrid = new Vector2Int(next.X, next.Y);
        if (npc.Movement.Begin(targetGrid, new Vector3(next.X, 0f, next.Y)))
        {
            npc.LastEvent = "moving";
            npc.Failure = string.Empty;
        }
        else
        {
            npc.LastEvent = "blocked";
            npc.Failure = npc.Movement.FailureReason;
        }
    }

    private WorldObservation BuildObservation(NpcState npc)
    {
        // The static arena is globally mapped, but objective identity is private:
        // every brain sees only its own key and its own goal as interactable tiles.
        var visible = new List<CellPerception>(GridSize * GridSize);
        for (int x = 0; x < GridSize; x++)
        {
            for (int y = 0; y < GridSize; y++)
            {
                Vector2Int cell = new Vector2Int(x, y);
                TileType tile = _walls.Contains(cell) ? TileType.Wall : TileType.Empty;
                if (cell == npc.AssignedKey) tile = TileType.Key;
                if (cell == npc.AssignedGoal) tile = TileType.Goal;
                visible.Add(new CellPerception { X = x, Y = y, TileType = tile });
            }
        }

        return new WorldObservation
        {
            Step = _cognitiveTick,
            Position = new Coord(npc.GridPosition.x, npc.GridPosition.y),
            Energy = npc.Energy,
            MaxEnergy = MaxEnergy,
            VisibleCells = visible,
            LastActionEvent = npc.LastEvent == "blocked" ? "blocked" : npc.LastEvent,
            ActiveGoal = new Coord(npc.AssignedGoal.x, npc.AssignedGoal.y),
            HasKey = npc.HasKey,
            GoalReached = npc.ReachedGoal,
            ScenarioName = "unity_six_npcs_six_keys_six_goals"
        };
    }

    private int Count(Func<NpcState, bool> predicate)
    {
        int count = 0;
        foreach (NpcState npc in _npcs)
            if (predicate(npc)) count++;
        return count;
    }

    private int CountDistinctBrains()
    {
        var brains = new HashSet<NPCBrain>();
        foreach (NpcState npc in _npcs)
            if (npc.Brain != null) brains.Add(npc.Brain);
        return brains.Count;
    }

    private int CountMarkers(string prefix)
    {
        int count = 0;
        foreach (GameObject marker in _markers)
            if (marker != null && marker.name.StartsWith("BURHAN_6x6_" + prefix, StringComparison.Ordinal))
                count++;
        return count;
    }

    public string GetNpcReport(int index)
    {
        if (index < 0 || index >= _npcs.Count) throw new ArgumentOutOfRangeException("index");
        NpcState npc = _npcs[index];
        Vector3 actual = npc.Agent == null ? Vector3.zero : npc.Agent.transform.position;
        return "npc=" + npc.Index + ";start=" + StartCells[index]
            + ";key=" + npc.AssignedKey + ";keyCollected=" + npc.HasKey
            + ";goal=" + npc.AssignedGoal + ";goalReached=" + npc.ReachedGoal
            + ";grid=" + npc.GridPosition + ";transform=" + actual.ToString("F3")
            + ";moved=" + (Vector3.Distance(npc.SpawnPosition, actual) > 0.25f)
            + ";event=" + npc.LastEvent + ";failure=" + npc.Failure;
    }

    public static Vector2Int GetAssignedKey(int npcIndex)
    {
        if (npcIndex < 0 || npcIndex >= AgentCount) throw new ArgumentOutOfRangeException("npcIndex");
        return KeyCells[npcIndex];
    }

    public static Vector2Int GetAssignedGoal(int npcIndex)
    {
        if (npcIndex < 0 || npcIndex >= AgentCount) throw new ArgumentOutOfRangeException("npcIndex");
        return GoalCells[npcIndex];
    }

    // These exact predicates gate runtime collection and completion interactions.
    public static bool IsKeyAssignedToNpc(int npcIndex, Vector2Int key)
    {
        return npcIndex >= 0 && npcIndex < AgentCount && KeyCells[npcIndex] == key;
    }

    public static bool IsGoalAssignedToNpc(int npcIndex, Vector2Int goal)
    {
        return npcIndex >= 0 && npcIndex < AgentCount && GoalCells[npcIndex] == goal;
    }

    public static bool TryValidateAssignmentTable(Vector2Int[] keys, Vector2Int[] goals, out string error)
    {
        error = string.Empty;
        if (keys == null || goals == null || keys.Length != AgentCount || goals.Length != AgentCount)
        {
            error = "exactly_six_keys_and_six_goals_required";
            return false;
        }
        if (!AreUnique(keys))
        {
            error = "duplicate_key_coordinate";
            return false;
        }
        if (!AreUnique(goals))
        {
            error = "duplicate_goal_coordinate";
            return false;
        }
        return true;
    }

    private static bool AreUnique(Vector2Int[] cells)
    {
        if (cells == null) return false;
        var unique = new HashSet<Vector2Int>();
        foreach (Vector2Int cell in cells)
            if (!unique.Add(cell)) return false;
        return true;
    }

    private void OnGUI()
    {
        GUI.Box(new Rect(12, 12, 540, 170), "BURHAN — Six Independent Keys / Six Independent Goals");
        GUI.Label(new Rect(24, 42, 510, 20), "Map: 32x32 | NPCs: " + ActiveNpcCount
            + " | Keys: " + KeysCollectedCount + "/6 | Goals: " + GoalsReachedCount + "/6");
        GUI.Label(new Rect(24, 66, 510, 20), "Unique assignments: keys=" + AllKeyAssignmentsUnique
            + "; goals=" + AllGoalAssignmentsUnique + " | NavMesh routes=" + AllRoutesComplete);
        GUI.Label(new Rect(24, 90, 510, 20), "Moved=" + NpcsThatMovedCount + "/6 | tick=" + CognitiveTickCount
            + " | NavMesh vertices=" + _navMeshVertexCount);
        for (int i = 0; i < _npcs.Count; i++)
            GUI.Label(new Rect(24, 116 + i * 18, 510, 18), GetNpcReport(i));
    }
}

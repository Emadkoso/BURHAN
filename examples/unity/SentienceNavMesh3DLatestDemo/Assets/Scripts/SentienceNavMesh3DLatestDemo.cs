// Copyright (c) 2026. See repository LICENSE and package notices.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using Sentience.CognitiveAI;
using UnityEngine;
using UnityEngine.AI;

/// <summary>
/// Independent 3D NavMesh qualification scene for the current in-repository NPCBrain.
/// Unity NavMeshAgent executes movement; NPCBrain observes, plans, and chooses each grid step.
/// </summary>
public sealed class SentienceNavMesh3DLatestDemo : MonoBehaviour
{
    private const int GridSize = 15;
    private const int AgentCount = 6;
    private const int VisionRadius = 3;
    private const float CognitiveTick = 0.25f;
    private const float MaxEnergy = 200f;

    private readonly HashSet<Vector2Int> _walls = new HashSet<Vector2Int>();
    private readonly HashSet<Vector2Int> _hazards = new HashSet<Vector2Int>();
    private readonly HashSet<Vector2Int> _caches = new HashSet<Vector2Int>();
    private readonly Vector2Int _key = new Vector2Int(2, 12);
    private readonly Vector2Int _door = new Vector2Int(11, 7);
    private readonly Vector2Int _goal = new Vector2Int(13, 13);
    private readonly List<NpcState> _npcs = new List<NpcState>();

    private NavMeshDataInstance _navMeshInstance;
    private float _tickTimer;
    private int _step;
    private double _lastTickMs;
    private int _deceptions;
    private bool _dynamicObstacleAdded;
    private int _navMeshSourceCount;
    private int _navMeshVertexCount;
    private bool _navMeshDataCreated;

    // Read-only runtime diagnostics used by the Unity Play Mode acceptance suite.
    public int ActiveNpcCount => _npcs.Count;
    public int CognitiveTickCount => _step;

    // Counts only real Transform displacement from the post-NavMesh-spawn position.
    // In this demo, movement can occur only through NPCBrain decisions and MovementExecutor.
    public int NpcsThatMovedCount
    {
        get
        {
            int count = 0;
            foreach (NpcState npc in _npcs)
            {
                if (npc.Agent != null &&
                    Vector3.Distance(npc.SpawnPosition, npc.Agent.transform.position) > 0.25f)
                    count++;
            }
            return count;
        }
    }

    public int NpcsWithDistinctBrainsCount
    {
        get
        {
            int distinct = 0;
            var seen = new List<NPCBrain>();
            foreach (NpcState npc in _npcs)
            {
                if (npc.Brain == null) continue;
                bool alreadySeen = false;
                foreach (NPCBrain existing in seen)
                {
                    if (ReferenceEquals(existing, npc.Brain))
                    {
                        alreadySeen = true;
                        break;
                    }
                }
                if (!alreadySeen)
                {
                    seen.Add(npc.Brain);
                    distinct++;
                }
            }
            return distinct;
        }
    }

    public int NpcsWithBrainsCount
    {
        get
        {
            int count = 0;
            foreach (NpcState npc in _npcs)
                if (npc.Brain != null) count++;
            return count;
        }
    }

    public int NpcsOnNavMeshCount
    {
        get
        {
            int count = 0;
            foreach (NpcState npc in _npcs)
                if (npc.Agent != null && npc.Agent.enabled && npc.Agent.isOnNavMesh) count++;
            return count;
        }
    }

    public int NpcsWithDecisionsCount
    {
        get
        {
            int count = 0;
            foreach (NpcState npc in _npcs)
                if (npc.Brain != null && npc.LastCommand != "not_run") count++;
            return count;
        }
    }

    private sealed class NpcState
    {
        public NPCBrain Brain;
        public NavMeshAgent Agent;
        public Vector2Int GridPosition;
        public Vector2Int PendingPosition;
        public MovementExecutor Movement;
        public string LastEventDetail = string.Empty;
        public bool HasKey;
        public bool ReachedGoal;
        public float Energy = MaxEnergy;
        public string LastEvent = "none";
        public string LastCommand = "not_run";
        public string LastTarget = "-";
        public bool SpawnOnNavMesh;
        public bool WarpSucceeded;
        public Renderer Renderer;
        public Vector3 SpawnPosition;
    }

    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
    private static void Bootstrap()
    {
        if (FindObjectOfType<SentienceNavMesh3DLatestDemo>() == null)
            new GameObject("BURHAN Latest NPCBrain NavMesh 3D Test")
                .AddComponent<SentienceNavMesh3DLatestDemo>();
    }

    private void Awake()
    {
        UnityEngine.Debug.Log("[BURHAN] Latest NPCBrain demo Awake. Managed C# brain path; Windows native DLL is not used by this scene.");
        BuildWorld();
        BakeNavMesh();
        if (!_navMeshDataCreated || !_navMeshInstance.valid || _navMeshVertexCount == 0)
            UnityEngine.Debug.LogError("[BURHAN] NavMesh initialization failed: sources=" + _navMeshSourceCount
                + "; dataCreated=" + _navMeshDataCreated + "; instanceValid=" + _navMeshInstance.valid
                + "; vertices=" + _navMeshVertexCount);
        else
            UnityEngine.Debug.Log("[BURHAN] Runtime NavMesh built and registered: sources=" + _navMeshSourceCount
                + "; vertices=" + _navMeshVertexCount + "; instanceValid=" + _navMeshInstance.valid);
        CreateMarkers();
        ConfigureCameraAndLight();
        SpawnNpcs();
        UnityEngine.Debug.Log("[BURHAN] Spawn complete. NPC count=" + _npcs.Count);
    }

    private void OnDestroy()
    {
        if (_navMeshInstance.valid)
            NavMesh.RemoveNavMeshData(_navMeshInstance);
    }

    private void Update()
    {
        _tickTimer += Time.deltaTime;
        if (_tickTimer < CognitiveTick) return;
        _tickTimer = 0f;

        var timer = Stopwatch.StartNew();
        for (int i = 0; i < _npcs.Count; i++)
            TickNpc(_npcs[i]);
        timer.Stop();

        _lastTickMs = timer.Elapsed.TotalMilliseconds;
        _deceptions = 0;
        foreach (var npc in _npcs)
            _deceptions += npc.Brain.Beliefs.DeceptionsDetected;
        _step++;

        if (!_dynamicObstacleAdded && _step == 14)
            AddDynamicObstacle();
    }

    private void BuildWorld()
    {
        for (int y = 0; y < GridSize; y++)
        {
            if (y != 4 && y != 5 && y != 10 && y != 11)
                _walls.Add(new Vector2Int(7, y));
            if (y != 7 && y != 8)
                _walls.Add(new Vector2Int(11, y));
        }
        for (int x = 1; x <= 5; x++)
            if (x != 3) _walls.Add(new Vector2Int(x, 8));

        _walls.Add(new Vector2Int(5, 1));
        _hazards.Add(new Vector2Int(4, 1));
        _hazards.Add(new Vector2Int(6, 5));
        _hazards.Add(new Vector2Int(9, 7));
        _caches.Add(new Vector2Int(3, 5));
        _caches.Add(new Vector2Int(8, 10));
    }

    private void BakeNavMesh()
    {
        var ground = GameObject.CreatePrimitive(PrimitiveType.Cube);
        ground.name = "BURHAN_NavMesh_Ground";
        ground.transform.position = new Vector3(7f, -0.5f, 7f);
        ground.transform.localScale = new Vector3(16f, 1f, 16f);
        ground.GetComponent<Renderer>().material.color = new Color(0.18f, 0.22f, 0.27f);

        foreach (var cell in _walls)
        {
            var wall = GameObject.CreatePrimitive(PrimitiveType.Cube);
            wall.name = "Wall_" + cell.x + "_" + cell.y;
            wall.transform.position = new Vector3(cell.x, 0.75f, cell.y);
            wall.transform.localScale = new Vector3(0.95f, 1.5f, 0.95f);
            wall.GetComponent<Renderer>().material.color = new Color(0.68f, 0.22f, 0.18f);
        }

        var settings = NavMesh.GetSettingsByID(0);
        settings.agentRadius = 0.25f;
        settings.agentClimb = 0.4f;
        var sources = new List<NavMeshBuildSource>();
        var markups = new List<NavMeshBuildMarkup>();
        var bounds = new Bounds(new Vector3(7f, 1f, 7f), new Vector3(19f, 6f, 19f));
        NavMeshBuilder.CollectSources(bounds, ~0, NavMeshCollectGeometry.RenderMeshes, 0, markups, sources);
        _navMeshSourceCount = sources.Count;
        var data = NavMeshBuilder.BuildNavMeshData(settings, sources, bounds, Vector3.zero, Quaternion.identity);
        _navMeshDataCreated = data != null;
        if (data != null)
            _navMeshInstance = NavMesh.AddNavMeshData(data);
        _navMeshVertexCount = NavMesh.CalculateTriangulation().vertices.Length;
    }

    private void CreateMarkers()
    {
        foreach (var cell in _hazards)
            CreateMarker("Hazard", cell, new Color(0.9f, 0.35f, 0.05f), PrimitiveType.Cube);
        foreach (var cell in _caches)
            CreateMarker("EnergyCache", cell, new Color(0.05f, 0.55f, 0.95f), PrimitiveType.Cube);
        CreateMarker("Key", _key, new Color(1f, 0.85f, 0.05f), PrimitiveType.Cylinder);
        CreateMarker("LockedDoor", _door, new Color(0.6f, 0.2f, 0.8f), PrimitiveType.Cylinder);
        CreateMarker("Goal", _goal, new Color(0.1f, 0.9f, 0.25f), PrimitiveType.Cylinder);
    }

    private static void CreateMarker(string label, Vector2Int cell, Color color, PrimitiveType type)
    {
        var marker = GameObject.CreatePrimitive(type);
        marker.name = label + "_" + cell.x + "_" + cell.y;
        marker.transform.position = new Vector3(cell.x, 0.08f, cell.y);
        marker.transform.localScale = type == PrimitiveType.Cube
            ? new Vector3(0.82f, 0.08f, 0.82f)
            : new Vector3(0.48f, 0.25f, 0.48f);
        marker.GetComponent<Renderer>().material.color = color;
        Destroy(marker.GetComponent<Collider>());
    }

    private void ConfigureCameraAndLight()
    {
        var camera = Camera.main;
        if (camera == null)
        {
            var cameraObject = new GameObject("Main Camera");
            cameraObject.tag = "MainCamera";
            camera = cameraObject.AddComponent<Camera>();
        }
        camera.transform.position = new Vector3(7f, 18f, -5f);
        camera.transform.rotation = Quaternion.Euler(58f, 0f, 0f);
        camera.orthographic = true;
        camera.orthographicSize = 10f;
        if (FindObjectOfType<Light>() == null)
        {
            var lightObject = new GameObject("Directional Light");
            var light = lightObject.AddComponent<Light>();
            light.type = LightType.Directional;
            light.intensity = 1.1f;
            light.transform.rotation = Quaternion.Euler(50f, -30f, 0f);
        }
    }

    private void SpawnNpcs()
    {
        for (int i = 0; i < AgentCount; i++)
        {
            var start = new Vector2Int(i % 2, i / 2);
            var capsule = GameObject.CreatePrimitive(PrimitiveType.Capsule);
            capsule.name = "Latest_NPCBrain_Agent_" + i;
            capsule.transform.position = new Vector3(start.x, 0.65f, start.y);
            capsule.GetComponent<Renderer>().material.color = Color.HSVToRGB(i / (float)AgentCount, 0.75f, 0.95f);

            var agent = capsule.AddComponent<NavMeshAgent>();
            agent.radius = 0.25f;
            agent.height = 1.3f;
            agent.speed = 4.6f;
            agent.acceleration = 12f;
            agent.angularSpeed = 720f;
            agent.stoppingDistance = 0.12f;
            agent.obstacleAvoidanceType = ObstacleAvoidanceType.HighQualityObstacleAvoidance;
            agent.updatePosition = true;
            agent.updateRotation = true;
            agent.autoRepath = true;
            agent.isStopped = false;

            bool sampled = NavMesh.SamplePosition(capsule.transform.position, out var hit, 2f, NavMesh.AllAreas);
            bool warped = sampled && agent.Warp(hit.position);

            UnityEngine.Debug.Log("[BURHAN] Spawn NPC " + i + ": sampled=" + sampled + "; warp=" + warped
                + "; isOnNavMesh=" + agent.isOnNavMesh + "; position=" + capsule.transform.position.ToString("F2"));
            _npcs.Add(new NpcState
            {
                Brain = new NPCBrain(seed: 100 + i, maxEnergy: MaxEnergy),
                Agent = agent,
                Movement = new MovementExecutor(agent),
                GridPosition = start,
                SpawnOnNavMesh = agent.isOnNavMesh,
                WarpSucceeded = warped,
                Renderer = capsule.GetComponent<Renderer>(),
                SpawnPosition = capsule.transform.position
            });
        }
    }

    private void TickNpc(NpcState npc)
    {
        if (npc.ReachedGoal || npc.Energy <= 0f) return;

        if (npc.Movement != null && npc.Movement.CurrentState == MovementExecutor.State.Moving)
        {
            var movementState = npc.Movement.Tick();
            if (movementState == MovementExecutor.State.Moving)
            {
                UnityEngine.Debug.Log("[BURHAN][NPC] movement pending: target=" + npc.Movement.TargetGrid
                    + "; pathPending=" + npc.Agent.pathPending + "; hasPath=" + npc.Agent.hasPath
                    + "; remaining=" + npc.Agent.remainingDistance.ToString("F2")
                    + "; velocity=" + npc.Agent.velocity.magnitude.ToString("F2"));
                return;
            }
            if (movementState == MovementExecutor.State.Arrived)
            {
                // NavMeshAgent owns the transform; synchronize logical coordinates from actual position.
                npc.GridPosition = MovementExecutor.WorldToGrid(npc.Agent.transform.position);
                npc.LastEvent = "moved";
                npc.LastEventDetail = string.Empty;
            }
            else
            {
                // Normalize all executor failures to the brain's canonical blocked feedback.
                npc.LastEvent = "blocked";
                npc.LastEventDetail = npc.Movement.FailureReason;
            }
            string remaining = npc.Agent != null && npc.Agent.isOnNavMesh && npc.Agent.hasPath
                ? npc.Agent.remainingDistance.ToString("F3")
                : "unavailable";
            string moveEnd = "[BURHAN][MOVE-END] npc=" + npc.Agent.name
                + "; state=" + movementState
                + "; reason=" + npc.Movement.FailureReason
                + "; target=" + npc.Movement.TargetGrid
                + "; logical=" + npc.GridPosition
                + "; transform=" + npc.Agent.transform.position.ToString("F3")
                + "; velocity=" + npc.Agent.velocity.ToString("F3")
                + "; remaining=" + remaining
                + "; pathPending=" + npc.Agent.pathPending
                + "; hasPath=" + npc.Agent.hasPath
                + "; pathStatus=" + npc.Agent.pathStatus;
            if (movementState == MovementExecutor.State.Arrived)
                UnityEngine.Debug.Log(moveEnd);
            else
                UnityEngine.Debug.LogWarning(moveEnd);
        }

        var observation = BuildObservation(npc);
        var command = npc.Brain.Step(observation);
        npc.LastCommand = command.Action.ToString();
        npc.LastTarget = command.Target.HasValue ? command.Target.Value.X + "," + command.Target.Value.Y : "-";
        string activeGoal = npc.HasKey ? _goal.x + "," + _goal.y : _key.x + "," + _key.y;
        UnityEngine.Debug.Log("[BURHAN][NPC] step=" + _step + "; pos=" + npc.GridPosition
            + "; goal=" + activeGoal + "; action=" + command.Action
            + "; target=" + npc.LastTarget + "; reason=" + command.IntentReason
            + "; algorithm=" + command.AlgorithmUsed
            + "; antiStuck=" + npc.Brain.AntiStuck.IsStuck()
            + "; stuckEvents=" + npc.Brain.AntiStuck.StuckEvents
            + "; astarFailures=" + npc.Brain.Meta.ConsecutiveAStarFailures
            + "; priorEvent=" + npc.LastEvent
            + "; priorDetail=" + (string.IsNullOrEmpty(npc.LastEventDetail) ? "none" : npc.LastEventDetail));
        npc.Energy = Mathf.Max(0f, npc.Energy - 0.15f);

        if (command.Action == ActionType.Interact)
        {
            if (npc.GridPosition == _key && !npc.HasKey)
            {
                npc.HasKey = true;
                npc.LastEvent = "picked_key";
            }
            else if (npc.GridPosition == _goal && npc.HasKey)
            {
                npc.ReachedGoal = true;
                npc.LastEvent = "goal_reached";
                npc.Renderer.material.color = Color.green;
            }
            else if (_caches.Contains(npc.GridPosition))
            {
                npc.Energy = Mathf.Min(MaxEnergy, npc.Energy + 25f);
                npc.LastEvent = "collected_cache";
            }
            else npc.LastEvent = "interacted";
            return;
        }

        if (command.Action == ActionType.Wait || !command.Target.HasValue)
        {
            npc.LastEvent = "waiting";
            return;
        }

        var next = command.Target.Value;

        // The cognitive planner may propose a coordinate beyond the finite 15x15 arena.
        // Reject it before NavMesh projection; never clamp or silently redirect the action.
        if (next.X < 0 || next.Y < 0 || next.X >= GridSize || next.Y >= GridSize)
        {
            npc.LastEvent = "blocked";
            npc.LastEventDetail = "target_out_of_bounds; target=(" + next.X + "," + next.Y +
                "); valid=[0.." + (GridSize - 1) + "]";
            UnityEngine.Debug.LogWarning("[BURHAN][NPC] Rejected target: " + npc.LastEventDetail
                + "; position=" + npc.GridPosition + "; step=" + _step);
            return;
        }

        if (!npc.Agent.isOnNavMesh)
        {
            npc.LastEvent = "blocked";
            npc.LastEventDetail = "agent_off_navmesh_before_command";
            UnityEngine.Debug.LogError("[BURHAN][NPC] Rejected movement: " + npc.LastEventDetail
                + "; position=" + npc.GridPosition + "; target=" + next + "; step=" + _step);
            return;
        }

        // Normalize the target to the walkable floor BEFORE MovementExecutor calls SamplePosition.
        const float walkableGroundY = 0f;
        var destination = new Vector3(next.X, walkableGroundY, next.Y);
        if (npc.Movement.Begin(new Vector2Int(next.X, next.Y), destination))
        {
            npc.LastEvent = "moving";
            npc.LastEventDetail = string.Empty;
        }
        else
        {
            npc.LastEvent = "blocked";
            npc.LastEventDetail = npc.Movement.FailureReason;
        }
    }

    private WorldObservation BuildObservation(NpcState npc)
    {
        var visible = new List<CellPerception>();
        for (int x = -VisionRadius; x <= VisionRadius; x++)
        {
            for (int y = -VisionRadius; y <= VisionRadius; y++)
            {
                int cx = npc.GridPosition.x + x;
                int cy = npc.GridPosition.y + y;
                if (cx < 0 || cy < 0 || cx >= GridSize || cy >= GridSize) continue;

                var cell = new CellPerception { X = cx, Y = cy, TileType = TileAt(cx, cy) };
                if (cx == 3 && cy == 2)
                {
                    cell.TileType = TileType.Sign;
                    cell.SignSource = "liar_bot";
                    cell.SignClaim = new SignClaim("goal", 5, 1);
                }
                else if (cx == 3 && cy == 6)
                {
                    cell.TileType = TileType.Sign;
                    cell.SignSource = "scout_honest";
                    cell.SignClaim = new SignClaim("key", _key.x, _key.y);
                }
                visible.Add(cell);
            }
        }

        GridBoundaryPerception.AddVisibleBoundaryWalls(
            visible,
            npc.GridPosition.x - VisionRadius,
            npc.GridPosition.x + VisionRadius,
            npc.GridPosition.y - VisionRadius,
            npc.GridPosition.y + VisionRadius,
            GridSize,
            GridSize);

        return new WorldObservation
        {
            Step = _step,
            Position = new Coord(npc.GridPosition.x, npc.GridPosition.y),
            Energy = npc.Energy,
            MaxEnergy = MaxEnergy,
            VisibleCells = visible,
            LastActionEvent = npc.LastEvent == "blocked" ? "blocked" : npc.LastEvent,
            ActiveGoal = npc.HasKey ? new Coord(_goal.x, _goal.y) : new Coord(_key.x, _key.y),
            HasKey = npc.HasKey,
            GoalReached = npc.ReachedGoal,
            ScenarioName = "unity_navmesh3d_latest_npcbrain"
        };
    }

    private TileType TileAt(int x, int y)
    {
        var cell = new Vector2Int(x, y);
        if (_walls.Contains(cell)) return TileType.Wall;
        if (_hazards.Contains(cell)) return TileType.Hazard;
        if (_caches.Contains(cell)) return TileType.Cache;
        if (cell == _key) return TileType.Key;
        if (cell == _door) return TileType.Door;
        if (cell == _goal) return TileType.Goal;
        return TileType.Empty;
    }

    private void AddDynamicObstacle()
    {
        _dynamicObstacleAdded = true;
        var obstacleObject = GameObject.CreatePrimitive(PrimitiveType.Cube);
        obstacleObject.name = "Dynamic_NavMesh_Obstacle";
        obstacleObject.transform.position = new Vector3(7f, 0.75f, 4f);
        obstacleObject.transform.localScale = new Vector3(0.95f, 1.5f, 0.95f);
        obstacleObject.GetComponent<Renderer>().material.color = new Color(0.95f, 0.12f, 0.35f);
        var obstacle = obstacleObject.AddComponent<NavMeshObstacle>();
        obstacle.carving = true;
    }

    private void OnGUI()
    {
        int reached = 0;
        int withKey = 0;
        foreach (var npc in _npcs)
        {
            if (npc.ReachedGoal) reached++;
            if (npc.HasKey) withKey++;
        }
        GUI.Box(new Rect(12, 12, 1180, 500), "BURHAN — Latest NPCBrain / Unity 3D NavMesh Diagnostics");
        GUI.Label(new Rect(24, 42, 1140, 20), "RUNTIME BUILD: ground-y0 + grid-bounds-guard | expected PR #154 (based on #153)");
        GUI.Label(new Rect(24, 65, 1140, 20), "NPCs: " + _npcs.Count + " | Keys: " + withKey + " | Goals: " + reached +
            " | Cognitive step: " + _step + " | Deceptions: " + _deceptions +
            " | Tick: " + _lastTickMs.ToString("F3") + " ms");
        GUI.Label(new Rect(24, 88, 1140, 20), "NavMesh sources=" + _navMeshSourceCount + " data=" + _navMeshDataCreated +
            " vertices=" + _navMeshVertexCount + " | grid=[0.." + (GridSize - 1) + "] | destination Y=0 BEFORE SamplePosition");
        for (int i = 0; i < _npcs.Count; i++)
        {
            var npc = _npcs[i];
            string nav = npc.Agent != null && npc.Agent.isOnNavMesh ? "ON" : "OFF";
            string path = npc.Agent == null ? "NO_AGENT" :
                (npc.Agent.pathPending ? "PENDING" : npc.Agent.pathStatus.ToString());
            float speed = npc.Agent == null ? 0f : npc.Agent.velocity.magnitude;
            float remaining = npc.Agent == null || !npc.Agent.isOnNavMesh || !npc.Agent.hasPath
                ? -1f : npc.Agent.remainingDistance;
            int y = 116 + i * 54;
            GUI.Label(new Rect(24, y, 1140, 20),
                "NPC " + i + " [" + npc.LastEvent + "] cmd=" + npc.LastCommand +
                " target=" + npc.LastTarget + " state=" + (npc.Movement == null ? "NO_EXECUTOR" : npc.Movement.CurrentState.ToString()) +
                " nav=" + nav + " spawn=" + npc.SpawnOnNavMesh + "/" + npc.WarpSucceeded +
                " path=" + path + " speed=" + speed.ToString("F2") +
                " remaining=" + remaining.ToString("F1"));
            string detail = string.IsNullOrEmpty(npc.LastEventDetail) ? "detail=none" : "detail=" + npc.LastEventDetail;
            int split = Math.Min(125, detail.Length);
            GUI.Label(new Rect(42, y + 19, 1120, 20), detail.Substring(0, split));
            if (detail.Length > split)
                GUI.Label(new Rect(42, y + 37, 1120, 20), detail.Substring(split));
        }
        GUI.Label(new Rect(24, 475, 1140, 18), "Managed C# path; Windows native DLL is not exercised.");
    }
}

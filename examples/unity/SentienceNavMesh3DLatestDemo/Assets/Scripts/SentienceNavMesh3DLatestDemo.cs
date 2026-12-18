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

    private sealed class NpcState
    {
        public NPCBrain Brain;
        public NavMeshAgent Agent;
        public Vector2Int GridPosition;
        public Vector2Int PendingPosition;
        public bool HasPendingMove;
        public bool HasKey;
        public bool ReachedGoal;
        public float Energy = MaxEnergy;
        public string LastEvent = "none";
        public string LastCommand = "not_run";
        public string LastTarget = "-";
        public bool SpawnOnNavMesh;
        public bool WarpSucceeded;
        public Vector3 IssuedDestination;
        public Vector3 LastProgressPosition;
        public float LastProgressRemaining = float.PositiveInfinity;
        public float LastProgressTime;
        public int RepathAttempts;
        public bool ManualExecution;
        public Renderer Renderer;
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
        BuildWorld();
        BakeNavMesh();
        CreateMarkers();
        ConfigureCameraAndLight();
        SpawnNpcs();
    }

    private void OnDestroy()
    {
        if (_navMeshInstance.valid)
            NavMesh.RemoveNavMeshData(_navMeshInstance);
    }

    private void Update()
    {
        // The brain chooses discrete grid steps; this fallback executes an accepted step
        // through the NavMeshAgent when path-following repeatedly stalls.
        for (int i = 0; i < _npcs.Count; i++)
            ExecuteManualMovement(_npcs[i], Time.deltaTime);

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
        var data = NavMeshBuilder.BuildNavMeshData(settings, sources, bounds, Vector3.zero, Quaternion.identity);
        _navMeshInstance = NavMesh.AddNavMeshData(data);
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
            agent.speed = 2.8f;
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

            _npcs.Add(new NpcState
            {
                Brain = new NPCBrain(seed: 100 + i, maxEnergy: MaxEnergy),
                Agent = agent,
                GridPosition = start,
                SpawnOnNavMesh = agent.isOnNavMesh,
                WarpSucceeded = warped,
                LastProgressPosition = agent.transform.position,
                LastProgressTime = Time.time,
                Renderer = capsule.GetComponent<Renderer>()
            });
        }
    }

    private void TickNpc(NpcState npc)
    {
        if (npc.ReachedGoal || npc.Energy <= 0f) return;

        if (npc.HasPendingMove)
        {
            if (npc.ManualExecution) return;
            // Recover an agent detached by a runtime NavMesh update before waiting on its path.
            if (!npc.Agent.isOnNavMesh)
            {
                if (NavMesh.SamplePosition(npc.Agent.transform.position, out var recoveryHit, 1.5f, NavMesh.AllAreas))
                {
                    npc.Agent.Warp(recoveryHit.position);
                    npc.Agent.isStopped = false;
                    npc.LastEvent = "navmesh_recovered";
                }
                if (!npc.Agent.isOnNavMesh)
                {
                    npc.HasPendingMove = false;
                    npc.LastEvent = "navmesh_recovery_failed";
                    return;
                }
            }

            // isStopped can be set by a host controller; this demo owns movement execution.
            if (npc.Agent.isStopped) npc.Agent.isStopped = false;
            if (npc.Agent.pathPending) return;

            if (npc.Agent.pathStatus != NavMeshPathStatus.PathComplete)
            {
                npc.Agent.ResetPath();
                npc.Agent.isStopped = false;
                bool restored = npc.Agent.SetDestination(npc.IssuedDestination);
                npc.LastEvent = restored ? "path_reissued" : "path_reissue_failed";
                npc.LastProgressTime = Time.time;
                if (!restored)
                {
                    npc.HasPendingMove = false;
                    return;
                }
                return;
            }

            float remaining = npc.Agent.remainingDistance;
            bool positionAdvanced = Vector3.Distance(npc.Agent.transform.position, npc.LastProgressPosition) > 0.04f;
            bool distanceReduced = !float.IsInfinity(remaining) && remaining + 0.04f < npc.LastProgressRemaining;
            if (positionAdvanced || distanceReduced)
            {
                npc.LastProgressPosition = npc.Agent.transform.position;
                npc.LastProgressRemaining = remaining;
                npc.LastProgressTime = Time.time;
                npc.RepathAttempts = 0;
            }

            if (remaining <= npc.Agent.stoppingDistance + 0.08f)
            {
                npc.GridPosition = npc.PendingPosition;
                npc.LastEvent = "moved";
                npc.HasPendingMove = false;
            }
            else if (Time.time - npc.LastProgressTime > 1.25f)
            {
                // A complete path with no physical progress is a host-execution stall, not a planning success.
                npc.RepathAttempts++;
                npc.Agent.ResetPath();
                npc.Agent.isStopped = false;
                bool restored = npc.Agent.SetDestination(npc.IssuedDestination);
                npc.LastProgressTime = Time.time;
                npc.LastProgressPosition = npc.Agent.transform.position;
                npc.LastProgressRemaining = float.PositiveInfinity;
                npc.LastEvent = restored ? "stalled_repath_" + npc.RepathAttempts : "stalled_repath_failed";
                if (!restored || npc.RepathAttempts >= 3)
                {
                    // Preserve the brain's selected adjacent cell and execute that same
                    // step through NavMeshAgent.Move instead of silently dropping it.
                    npc.Agent.ResetPath();
                    npc.Agent.isStopped = false;
                    npc.ManualExecution = true;
                    npc.LastEvent = "manual_execution_fallback";
                }
                return;
            }
            else return;
        }

        var observation = BuildObservation(npc);
        var command = npc.Brain.Step(observation);
        npc.LastCommand = command.Action.ToString();
        npc.LastTarget = command.Target.HasValue ? command.Target.Value.X + "," + command.Target.Value.Y : "-";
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
        var destination = new Vector3(next.X, npc.Agent.transform.position.y, next.Y);
        if (NavMesh.SamplePosition(destination, out var navHit, 0.45f, NavMesh.AllAreas))
        {
            npc.Agent.isStopped = false;
            npc.Agent.ResetPath();
            if (npc.Agent.SetDestination(navHit.position))
            {
                npc.PendingPosition = new Vector2Int(next.X, next.Y);
                npc.IssuedDestination = navHit.position;
                npc.LastProgressPosition = npc.Agent.transform.position;
                npc.LastProgressRemaining = float.PositiveInfinity;
                npc.LastProgressTime = Time.time;
                npc.RepathAttempts = 0;
                npc.HasPendingMove = true;
                npc.LastEvent = "moving";
            }
            else npc.LastEvent = "set_destination_failed";
        }
        else npc.LastEvent = "destination_off_navmesh";
    }

    private void ExecuteManualMovement(NpcState npc, float deltaTime)
    {
        if (npc == null || !npc.ManualExecution || !npc.HasPendingMove || npc.Agent == null)
            return;

        if (!npc.Agent.isOnNavMesh)
        {
            npc.LastEvent = "manual_fallback_off_navmesh";
            npc.ManualExecution = false;
            npc.HasPendingMove = false;
            return;
        }

        npc.Agent.isStopped = false;
        Vector3 target = npc.IssuedDestination;
        target.y = npc.Agent.transform.position.y;
        Vector3 offset = target - npc.Agent.transform.position;
        float distance = offset.magnitude;
        float arrival = Mathf.Max(0.16f, npc.Agent.stoppingDistance + 0.04f);

        if (distance <= arrival)
        {
            npc.GridPosition = npc.PendingPosition;
            npc.HasPendingMove = false;
            npc.ManualExecution = false;
            npc.LastEvent = "moved_manual_fallback";
            return;
        }

        // Move is still constrained to the NavMesh; only the execution mechanism changes.
        Vector3 displacement = offset.normalized * Mathf.Min(npc.Agent.speed * deltaTime, distance);
        npc.Agent.Move(displacement);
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

        return new WorldObservation
        {
            Step = _step,
            Position = new Coord(npc.GridPosition.x, npc.GridPosition.y),
            Energy = npc.Energy,
            MaxEnergy = MaxEnergy,
            VisibleCells = visible,
            LastActionEvent = npc.LastEvent,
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
        GUI.Box(new Rect(12, 12, 650, 300), "BURHAN — Latest NPCBrain / Unity 3D NavMesh Diagnostics");
        GUI.Label(new Rect(24, 42, 620, 20), "NPCs: " + _npcs.Count + " | Keys: " + withKey + " | Goals: " + reached +
            " | Cognitive step: " + _step + " | Deceptions: " + _deceptions);
        GUI.Label(new Rect(24, 65, 620, 20), "Tick: " + _lastTickMs.ToString("F3") + " ms | Compare brain command with NavMeshAgent state.");
        for (int i = 0; i < _npcs.Count; i++)
        {
            var npc = _npcs[i];
            string nav = npc.Agent != null && npc.Agent.isOnNavMesh ? "ON" : "OFF";
            string path = npc.Agent == null ? "NO_AGENT" :
                (npc.Agent.pathPending ? "PENDING" : npc.Agent.pathStatus.ToString());
            float speed = npc.Agent == null ? 0f : npc.Agent.velocity.magnitude;
            float remaining = npc.Agent == null || !npc.Agent.isOnNavMesh || !npc.Agent.hasPath
                ? -1f : npc.Agent.remainingDistance;
            GUI.Label(new Rect(24, 90 + i * 28, 625, 24),
                "NPC " + i + " [" + npc.LastEvent + "] cmd=" + npc.LastCommand +
                " target=" + npc.LastTarget + " nav=" + nav +
                " spawn=" + npc.SpawnOnNavMesh + "/" + npc.WarpSucceeded +
                " path=" + path + " speed=" + speed.ToString("F2") +
                " remaining=" + remaining.ToString("F1"));
        }
        GUI.Label(new Rect(24, 265, 620, 20), "Managed C# path; Windows native DLL is not exercised.");
    }
}

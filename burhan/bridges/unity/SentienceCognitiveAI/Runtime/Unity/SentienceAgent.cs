// Copyright (c) 2026 Emad Koso. All rights reserved. SENTIENCE proprietary software; use and distribution require a separate written license.

using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Tilemaps;

namespace Sentience.CognitiveAI
{
    public class SentienceAgent : MonoBehaviour
    {
        [Header("Configuration")]
        public SentienceConfig config;
        public int seed = 0;
        public float tickIntervalSeconds = 0.15f;

        [Header("Tilemap Integration")]
        public Tilemap worldTilemap;
        public TileBase wallTile;
        public TileBase hazardTile;
        public TileBase goalTile;
        public TileBase keyTile;
        public TileBase doorTile;
        public TileBase cacheTile;
        [Tooltip("Treat cells outside the Tilemap cell bounds as solid walls.")]
        public bool treatOutsideTilemapAsWall = false;

        [Header("Debug Gizmos")]
        public bool drawBeliefGizmos = true;
        public bool drawPlannedPath = true;

        private NPCBrain _brain;
        private float _timer;
        private int _step;
        private float _energy;
        private bool _hasKey;
        private bool _goalReached;
        private string _lastEvent = "none";
        private float _lastDamage;
        private NPCCommand _lastCommand;

        public NPCBrain Brain => _brain;

        private void Awake()
        {
            float maxE = config != null ? config.maxEnergy : 100f;
            _energy = config != null ? config.startEnergy : 100f;
            var budget = config != null ? config.ToBudgetConfig() : new BudgetConfig();
            bool persist = config == null || config.persistSourceTrustAcrossEpisodes;
            _brain = new NPCBrain(seed, maxE, budget, persist);
            Debug.Log("[BURHAN] SentienceAgent managed C# NPCBrain active; native DLL is not used by this component.", this);
            if (worldTilemap == null)
            {
                Debug.LogWarning("[BURHAN] SentienceAgent has no worldTilemap assigned; it will receive empty world observations.", this);
            }
            else
            {
                var missingTiles = new List<string>();
                if (wallTile == null) missingTiles.Add("wallTile");
                if (hazardTile == null) missingTiles.Add("hazardTile");
                if (goalTile == null) missingTiles.Add("goalTile");
                if (keyTile == null) missingTiles.Add("keyTile");
                if (doorTile == null) missingTiles.Add("doorTile");
                if (cacheTile == null) missingTiles.Add("cacheTile");
                if (missingTiles.Count > 0)
                    Debug.LogWarning("[BURHAN] SentienceAgent has unassigned Tilemap references: "
                        + string.Join(", ", missingTiles.ToArray())
                        + ". Empty Tilemap cells remain Empty; unassigned tile types cannot be recognized.", this);
            }
        }

        private void Update()
        {
            if (_goalReached || _energy <= 0f) return;

            _timer += Time.deltaTime;
            if (_timer < tickIntervalSeconds) return;
            _timer = 0f;

            StepTick();
        }

        public void StepTick()
        {
            var gridPos = worldTilemap != null
                ? worldTilemap.WorldToCell(transform.position)
                : new Vector3Int(Mathf.RoundToInt(transform.position.x), Mathf.RoundToInt(transform.position.y), 0);

            var currentCoord = new Coord(gridPos.x, gridPos.y);
            int radius = config != null ? config.visionRadius : 3;
            var visible = GatherVisibleCells(currentCoord, radius);

            var obs = new WorldObservation
            {
                Step = _step,
                Position = currentCoord,
                Energy = _energy,
                MaxEnergy = config != null ? config.maxEnergy : 100f,
                VisibleCells = visible,
                LastActionEvent = _lastEvent,
                LastDamage = _lastDamage,
                HasKey = _hasKey,
                GoalReached = _goalReached
            };

            _lastCommand = _brain.Step(obs);
            string target = _lastCommand.Target.HasValue
                ? _lastCommand.Target.Value.X + "," + _lastCommand.Target.Value.Y
                : "-";
            Debug.Log("[BURHAN][SentienceAgent] step=" + _step + "; position=" + currentCoord
                + "; action=" + _lastCommand.Action + "; target=" + target
                + "; tilemapAssigned=" + (worldTilemap != null));
            ExecuteCommand(_lastCommand, currentCoord);
            _step++;
        }

        private List<CellPerception> GatherVisibleCells(Coord center, int radius)
        {
            var list = new List<CellPerception>();
            if (worldTilemap == null) return list;

            for (int dx = -radius; dx <= radius; dx++)
            {
                for (int dy = -radius; dy <= radius; dy++)
                {
                    int x = center.X + dx;
                    int y = center.Y + dy;
                    var cell = new Vector3Int(x, y, 0);
                    var tile = worldTilemap.GetTile(cell);
                    TileType tt = TileType.Empty;
                    if (treatOutsideTilemapAsWall && !worldTilemap.cellBounds.Contains(cell)) tt = TileType.Wall;
                    else if (wallTile != null && tile == wallTile) tt = TileType.Wall;
                    else if (hazardTile != null && tile == hazardTile) tt = TileType.Hazard;
                    else if (doorTile != null && tile == doorTile) tt = TileType.Door;
                    else if (keyTile != null && tile == keyTile) tt = TileType.Key;
                    else if (cacheTile != null && tile == cacheTile) tt = TileType.Cache;
                    else if (goalTile != null && tile == goalTile) tt = TileType.Goal;

                    list.Add(new CellPerception { X = x, Y = y, TileType = tt });
                }
            }
            return list;
        }

        private void ExecuteCommand(NPCCommand cmd, Coord current)
        {
            _lastDamage = 0f;
            _lastEvent = "moved";
            var delta = ActionHelper.GetDelta(cmd.Action);
            var target = new Coord(current.X + delta.X, current.Y + delta.Y);

            if (cmd.Action == ActionType.Wait || cmd.Action == ActionType.Interact)
            {
                _energy = Mathf.Max(0f, _energy - 0.25f);
                return;
            }

            _energy = Mathf.Max(0f, _energy - 1f);
            if (worldTilemap != null)
            {
                var targetCell = new Vector3Int(target.X, target.Y, 0);
                var tile = worldTilemap.GetTile(targetCell);
                bool outsideTilemap = treatOutsideTilemapAsWall && !worldTilemap.cellBounds.Contains(targetCell);
                if (outsideTilemap || (wallTile != null && tile == wallTile) ||
                    (doorTile != null && tile == doorTile && !_hasKey))
                {
                    _lastEvent = "blocked";
                    string tileName = tile != null ? tile.name : "<outside-tilemap>";
                    Debug.LogWarning("[BURHAN][SentienceAgent] Rejected movement into blocked tile at "
                        + target + "; tile=" + tileName + "; hasKey=" + _hasKey, this);
                    return;
                }
                if (hazardTile != null && tile == hazardTile)
                {
                    _lastDamage = 5f;
                    _energy = Mathf.Max(0f, _energy - _lastDamage);
                    _lastEvent = "hazard";
                }
                else if (keyTile != null && tile == keyTile)
                {
                    _hasKey = true;
                    worldTilemap.SetTile(new Vector3Int(target.X, target.Y, 0), null);
                    _lastEvent = "picked_key";
                }
                else if (cacheTile != null && tile == cacheTile)
                {
                    _energy = Mathf.Min(config != null ? config.maxEnergy : 100f, _energy + 35f);
                    worldTilemap.SetTile(new Vector3Int(target.X, target.Y, 0), null);
                    _lastEvent = "collected_cache";
                }
                else if (goalTile != null && tile == goalTile)
                {
                    _goalReached = true;
                    _lastEvent = "goal_reached";
                    Debug.Log("[BURHAN][SentienceAgent] Goal reached at " + target + " after step " + _step + ".", this);
                }
                transform.position = worldTilemap.GetCellCenterWorld(new Vector3Int(target.X, target.Y, 0));
            }
            else
            {
                transform.position = new Vector3(target.X, target.Y, transform.position.z);
            }
        }

        private void OnDrawGizmos()
        {
            if (_brain == null) return;

            if (drawBeliefGizmos)
            {
                foreach (var kv in _brain.Beliefs.Cells)
                {
                    var c = kv.Key;
                    var b = kv.Value;
                    Color col = new Color(0.2f, 0.8f, 0.3f, 0.25f * b.Confidence);
                    if (b.TileType == TileType.Wall) col = new Color(0.3f, 0.3f, 0.3f, 0.5f);
                    else if (b.TileType == TileType.Hazard) col = new Color(1f, 0.2f, 0.2f, 0.5f);
                    else if (b.TileType == TileType.Goal) col = new Color(1f, 0.85f, 0.1f, 0.6f);

                    if (_brain.AntiStuck.IsBlacklisted(c, _step))
                        col = new Color(1f, 0f, 1f, 0.65f);

                    Gizmos.color = col;
                    Gizmos.DrawCube(new Vector3(c.X + 0.5f, c.Y + 0.5f, 0f), new Vector3(0.9f, 0.9f, 0.1f));
                }
            }

            if (drawPlannedPath && _brain.Navigator.CachedPath != null)
            {
                Gizmos.color = Color.cyan;
                var path = _brain.Navigator.CachedPath;
                for (int i = 0; i < path.Count - 1; i++)
                {
                    var a = new Vector3(path[i].X + 0.5f, path[i].Y + 0.5f, 0f);
                    var b = new Vector3(path[i + 1].X + 0.5f, path[i + 1].Y + 0.5f, 0f);
                    Gizmos.DrawLine(a, b);
                }
            }
        }
    }
}

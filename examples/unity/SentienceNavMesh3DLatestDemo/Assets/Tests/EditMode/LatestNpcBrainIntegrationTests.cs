using System.Collections.Generic;
using NUnit.Framework;
using Sentience.CognitiveAI;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.Tilemaps;
using UnityEngine.TestTools;

namespace BURHAN.Unity.LatestNpcBrain.Tests
{
    public sealed class LatestNpcBrainIntegrationTests
    {
        [Test]
        public void LatestNavMeshSceneHasItsRuntimeControllerAttached()
        {
            var previousSetup = EditorSceneManager.GetSceneManagerSetup();
            try
            {
                EditorSceneManager.OpenScene(
                    "Assets/Scenes/SentienceNavMesh3DLatestDemo.unity",
                    OpenSceneMode.Single);

                GameObject root = GameObject.Find("SentienceDemoRoot");
                Assert.IsNotNull(root, "The demo root must exist in the serialized scene.");

                bool controllerFound = false;
                foreach (MonoBehaviour component in root.GetComponents<MonoBehaviour>())
                {
                    if (component != null &&
                        component.GetType().Name == "SentienceNavMesh3DLatestDemo")
                    {
                        controllerFound = true;
                        break;
                    }
                }

                Assert.IsTrue(controllerFound,
                    "The NavMesh demo controller must be attached in the scene, not depend only on runtime bootstrap.");
            }
            finally
            {
                EditorSceneManager.RestoreSceneManagerSetup(previousSetup);
            }
        }

        [Test]
        public void CurrentPackageNpcBrainAcceptsWorldObservationAndReturnsCommand()
        {
            var brain = new NPCBrain(seed: 42, maxEnergy: 100f);
            var observation = new WorldObservation
            {
                Step = 0,
                Position = new Coord(1, 1),
                Energy = 100f,
                MaxEnergy = 100f,
                ActiveGoal = new Coord(3, 1),
                VisibleCells = new List<CellPerception>
                {
                    new CellPerception { X = 1, Y = 1, TileType = TileType.Empty },
                    new CellPerception { X = 2, Y = 1, TileType = TileType.Empty },
                    new CellPerception { X = 3, Y = 1, TileType = TileType.Goal }
                }
            };

            NPCCommand command = brain.Step(observation);

            Assert.IsNotNull(command);
            Assert.IsTrue(brain.Beliefs.Cells.ContainsKey(new Coord(3, 1)));
            Assert.IsFalse(string.IsNullOrEmpty(command.AlgorithmUsed));
        }

        [Test]
        public void UnassignedTileReferencesDoNotTurnEmptyTilemapCellsIntoWalls()
        {
            var gridObject = new GameObject("TestGrid", typeof(Grid));
            var tilemapObject = new GameObject("TestTilemap", typeof(Tilemap), typeof(TilemapRenderer));
            tilemapObject.transform.SetParent(gridObject.transform, false);

            var npcObject = new GameObject("TestNpc");
            npcObject.SetActive(false);
            var agent = npcObject.AddComponent<SentienceAgent>();
            agent.worldTilemap = tilemapObject.GetComponent<Tilemap>();

            LogAssert.Expect(LogType.Warning,
                "[BURHAN] SentienceAgent has unassigned Tilemap references: wallTile, hazardTile, goalTile, keyTile, doorTile, cacheTile. Empty Tilemap cells remain Empty; unassigned tile types cannot be recognized.");

            try
            {
                npcObject.SetActive(true);
                agent.StepTick();

                Coord origin = new Coord(0, 0);
                Assert.IsTrue(agent.Brain.Beliefs.Cells.ContainsKey(origin),
                    "The empty Tilemap origin must be observed.");
                Assert.AreEqual(TileType.Empty, agent.Brain.Beliefs.Cells[origin].TileType,
                    "A null wallTile reference must not classify a null Tilemap cell as a wall.");
            }
            finally
            {
                Object.DestroyImmediate(npcObject);
                Object.DestroyImmediate(gridObject);
            }
        }

        [Test]
        public void BoundaryWallPerceptionPreventsOutOfGridTargetsForAllSixDemoSpawns()
        {
            var starts = new[]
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

                Assert.IsTrue(visible.Exists(cell =>
                        cell.X == -1 && cell.Y == start.Y && cell.TileType == TileType.Wall),
                    "The west grid boundary must be perceived as a wall for spawn " + i + ".");

                var brain = new NPCBrain(seed: 100 + i, maxEnergy: 200f);
                NPCCommand command = brain.Step(new WorldObservation
                {
                    Step = 0,
                    Position = start,
                    Energy = 200f,
                    MaxEnergy = 200f,
                    ActiveGoal = new Coord(2, 12),
                    VisibleCells = visible
                });

                if (command.Target.HasValue)
                {
                    Coord target = command.Target.Value;
                    Assert.IsTrue(target.X >= 0 && target.Y >= 0 && target.X < 15 && target.Y < 15,
                        "Spawn " + i + " proposed an out-of-grid target " + target + ".");
                }
            }
        }

        [Test]
        public void CurrentPackageSemanticMemoryKeepsDirectObservationAndProvenance()
        {
            var memory = new SemanticMemoryStore();
            memory.Observe("door:north", "state", "open", "unity_world_sensor",
                SemanticEvidenceKind.DirectObservation, 1f, 10);

            Assert.IsTrue(memory.TryGet("door:north", "state", out var fact));
            Assert.AreEqual("open", fact.Value);
            Assert.AreEqual("unity_world_sensor", fact.SourceId);
            Assert.AreEqual(SemanticEvidenceKind.DirectObservation, fact.EvidenceKind);
        }

        [Test]
        public void CurrentPackageNpcBrainsKeepIndependentBeliefStores()
        {
            var first = new NPCBrain(seed: 1);
            var second = new NPCBrain(seed: 2);
            first.Step(new WorldObservation
            {
                Step = 0,
                Position = new Coord(0, 0),
                Energy = 100f,
                VisibleCells = new List<CellPerception>
                {
                    new CellPerception { X = 1, Y = 0, TileType = TileType.Wall }
                }
            });

            Assert.IsTrue(first.Beliefs.Cells.ContainsKey(new Coord(1, 0)));
            Assert.IsFalse(second.Beliefs.Cells.ContainsKey(new Coord(1, 0)));
        }
    }
}

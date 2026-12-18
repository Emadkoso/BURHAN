using System.Collections.Generic;
using NUnit.Framework;
using Sentience.CognitiveAI;

namespace BURHAN.Unity.LatestNpcBrain.Tests
{
    public sealed class LatestNpcBrainIntegrationTests
    {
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

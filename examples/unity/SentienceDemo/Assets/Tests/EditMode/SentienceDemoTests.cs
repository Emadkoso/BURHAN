// Copyright (c) 2026 ENTITY 8 / SENTIENCE Research. Licensed under the Apache License, Version 2.0.

using System.Collections.Generic;
using NUnit.Framework;
using Sentience.CognitiveAI;

namespace Sentience.Demo.Tests
{
    public class SentienceDemoTests
    {
        [Test]
        public void MultipleNpcsMaintainIsolatedCognitiveStates()
        {
            var brainA = new NPCBrain(seed: 1);
            var brainB = new NPCBrain(seed: 2);

            brainA.Step(new WorldObservation
            {
                Step = 0,
                Position = new Coord(1, 1),
                Energy = 100f,
                MaxEnergy = 100f,
                VisibleCells = new List<CellPerception>
                {
                    new CellPerception { X = 2, Y = 1, TileType = TileType.Wall }
                }
            });

            Assert.IsTrue(brainA.Beliefs.Cells.ContainsKey(new Coord(2, 1)));
            Assert.IsFalse(brainB.Beliefs.Cells.ContainsKey(new Coord(2, 1)));
        }

        [Test]
        public void CrossCellConfidenceIsIsolatedOnContradiction()
        {
            var bs = new BeliefStore();
            bs.UpdateFromObservation(0, new List<CellPerception>
            {
                new CellPerception { X = 1, Y = 1, TileType = TileType.Empty },
                new CellPerception { X = 2, Y = 2, TileType = TileType.Empty }
            });
            bs.UpdateFromObservation(1, new List<CellPerception>
            {
                new CellPerception { X = 1, Y = 1, TileType = TileType.Wall },
                new CellPerception { X = 2, Y = 2, TileType = TileType.Empty }
            });

            Assert.AreEqual(0.7f, bs.Get(new Coord(1, 1)).Confidence, 0.001f);
            Assert.AreEqual(1.0f, bs.Get(new Coord(2, 2)).Confidence, 0.001f);
        }

        [Test]
        public void SemanticMemoryPrefersDirectObservationOverUnverifiedClaim()
        {
            var memory = new SemanticMemoryStore();
            memory.Observe("cell:4:7", "tile_type", "Goal", "sign_1",
                SemanticEvidenceKind.UnverifiedClaim, 0.35f, 1);
            memory.Observe("cell:4:7", "tile_type", "Wall", "world_observation",
                SemanticEvidenceKind.DirectObservation, 1.0f, 2);

            Assert.IsTrue(memory.TryGet("cell:4:7", "tile_type", out var fact));
            Assert.AreEqual("Wall", fact.Value);
            Assert.AreEqual(SemanticEvidenceKind.DirectObservation, fact.EvidenceKind);
            Assert.AreEqual(0, memory.ConflictCount);
        }

        [Test]
        public void SemanticMemoryAbstainsOnEqualAuthorityIndependentConflict()
        {
            var memory = new SemanticMemoryStore();
            memory.Observe("door:west", "state", "open", "sensor_A",
                SemanticEvidenceKind.DirectObservation, 1.0f, 5);
            memory.Observe("door:west", "state", "closed", "sensor_B",
                SemanticEvidenceKind.DirectObservation, 1.0f, 5);

            Assert.IsFalse(memory.TryGet("door:west", "state", out _));
            Assert.IsTrue(memory.TryGetEntry("door:west", "state", out var entry));
            Assert.IsTrue(entry.HasConflict);
            Assert.AreEqual(1, memory.ConflictCount);
        }

        [Test]
        public void SemanticMemoryCapacityRemainsBounded()
        {
            var memory = new SemanticMemoryStore(2);
            memory.Observe("entity:1", "kind", "A", "source",
                SemanticEvidenceKind.DirectObservation, 1.0f, 1);
            memory.Observe("entity:2", "kind", "B", "source",
                SemanticEvidenceKind.DirectObservation, 1.0f, 2);
            memory.Observe("entity:3", "kind", "C", "source",
                SemanticEvidenceKind.DirectObservation, 1.0f, 3);

            Assert.AreEqual(2, memory.Count);
            Assert.IsFalse(memory.TryGet("entity:1", "kind", out _));
            Assert.IsTrue(memory.TryGet("entity:3", "kind", out _));
        }

        [Test]
        public void BeliefStoreMirrorsDirectObservationsIntoSemanticMemory()
        {
            var store = new BeliefStore();
            store.UpdateFromObservation(7, new List<CellPerception>
            {
                new CellPerception { X = 3, Y = 9, TileType = TileType.Goal },
                new CellPerception { X = 8, Y = 2, TileType = TileType.Unknown }
            });

            Assert.IsTrue(store.SemanticMemory.TryGet("cell:3:9", "tile_type", out var fact));
            Assert.AreEqual("Goal", fact.Value);
            Assert.IsFalse(store.SemanticMemory.TryGet("cell:8:2", "tile_type", out _));
        }
    }
}

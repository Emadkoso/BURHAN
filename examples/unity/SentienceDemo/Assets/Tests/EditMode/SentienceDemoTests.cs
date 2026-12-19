// Copyright (c) 2026 ENTITY 8 / SENTIENCE Research. All rights reserved. See the package LICENSE.

using System;
using System.Reflection;
using System.Collections.Generic;
using NUnit.Framework;
using Sentience.CognitiveAI;
using Sentience.Demo;
using UnityEngine;
using UnityEngine.Events;

namespace Sentience.Demo.Tests
{
    public class SentienceDemoTests
    {
        [Test]
        public void SimulationStopsAfterEveryNpcHasReachedItsGoal()
        {
            var gameObject = new GameObject("simulation-completion-test");
            try
            {
                var controller = gameObject.AddComponent<SentienceDemoController>();
                for (int i = 0; i < 3; i++)
                    controller.Npcs.Add(new DemoNpcState { Id = "npc-" + i, GoalReached = true });

                controller.StepSimulation();

                Assert.IsTrue(controller.SimulationCompleted);
                int completedStep = controller.CurrentStep;

                controller.StepSimulation();

                Assert.AreEqual(completedStep, controller.CurrentStep);
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(gameObject);
            }
        }

        [Test]
        public void RuntimeInteractionHandlerCanBeRegisteredAndUnregistered()
        {
            var gameObject = new GameObject("interaction-handler-test");
            try
            {
                var executor = gameObject.AddComponent<SentienceExistingNpcNavMeshExecutor>();
                UnityAction handler = () => { };

                executor.RegisterInteractHandler(handler);

                Assert.IsTrue(executor.UnregisterInteractHandler(handler));
                Assert.IsFalse(executor.UnregisterInteractHandler(handler));
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(gameObject);
            }
        }

        [Test]
        public void DuplicateRuntimeInteractionHandlerRegistrationInvokesOnlyOnce()
        {
            var gameObject = new GameObject("interaction-handler-duplicate-test");
            try
            {
                var executor = gameObject.AddComponent<SentienceExistingNpcNavMeshExecutor>();
                int invocationCount = 0;
                UnityAction handler = () => invocationCount++;

                executor.RegisterInteractHandler(handler);
                executor.RegisterInteractHandler(handler);

                var eventField = typeof(SentienceExistingNpcNavMeshExecutor).GetField(
                    "onInteract", BindingFlags.Instance | BindingFlags.NonPublic);
                Assert.IsNotNull(eventField);
                var interactionEvent = (UnityEvent)eventField.GetValue(executor);
                interactionEvent.Invoke();

                Assert.AreEqual(1, invocationCount);
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(gameObject);
            }
        }

        [Test]
        public void DestroyingExecutorRemovesRuntimeInteractionHandlers()
        {
            var gameObject = new GameObject("interaction-handler-destroy-test");
            var executor = gameObject.AddComponent<SentienceExistingNpcNavMeshExecutor>();
            int invocationCount = 0;
            UnityAction handler = () => invocationCount++;
            executor.RegisterInteractHandler(handler);

            var eventField = typeof(SentienceExistingNpcNavMeshExecutor).GetField(
                "onInteract", BindingFlags.Instance | BindingFlags.NonPublic);
            Assert.IsNotNull(eventField);
            var interactionEvent = (UnityEvent)eventField.GetValue(executor);

            UnityEngine.Object.DestroyImmediate(gameObject);
            interactionEvent.Invoke();

            Assert.AreEqual(0, invocationCount);
        }

        [Test]
        public void RuntimeInteractionHandlerRejectsNullAndDuplicateCleanupIsSafe()
        {
            var gameObject = new GameObject("interaction-handler-null-test");
            try
            {
                var executor = gameObject.AddComponent<SentienceExistingNpcNavMeshExecutor>();
                Assert.Throws<ArgumentNullException>(
                    () => executor.RegisterInteractHandler(null));
                Assert.IsFalse(executor.UnregisterInteractHandler(null));
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(gameObject);
            }
        }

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
        public void SemanticMemoryRetainsSupersededFactProvenance()
        {
            var memory = new SemanticMemoryStore();
            memory.Observe("door:west", "state", "unknown", "witness_A",
                SemanticEvidenceKind.UnverifiedClaim, 0.35f, 1);
            memory.Observe("door:west", "state", "open", "world_sensor",
                SemanticEvidenceKind.DirectObservation, 1.0f, 2);

            Assert.IsTrue(memory.TryGet("door:west", "state", out var current));
            Assert.AreEqual("open", current.Value);
            Assert.IsTrue(memory.TryGetEntry("door:west", "state", out var entry));
            Assert.AreEqual(1, entry.History.Count);
            Assert.AreEqual("unknown", entry.History[0].Value);
            Assert.AreEqual("witness_A", entry.History[0].SourceId);
            Assert.IsTrue(entry.History[0].IsSuperseded);
            Assert.AreEqual("world_sensor", entry.History[0].SupersededBySourceId);
            Assert.AreEqual(2, entry.History[0].SupersededAtStep);
        }

        [Test]
        public void SemanticMemoryHistoryRemainsBoundedPerFact()
        {
            var memory = new SemanticMemoryStore(historyCapacityPerEntry: 2);
            memory.Observe("door:west", "state", "closed", "sensor",
                SemanticEvidenceKind.DirectObservation, 1.0f, 1);
            memory.Observe("door:west", "state", "open", "sensor",
                SemanticEvidenceKind.DirectObservation, 1.0f, 2);
            memory.Observe("door:west", "state", "locked", "sensor",
                SemanticEvidenceKind.DirectObservation, 1.0f, 3);
            memory.Observe("door:west", "state", "ajar", "sensor",
                SemanticEvidenceKind.DirectObservation, 1.0f, 4);

            Assert.IsTrue(memory.TryGetEntry("door:west", "state", out var entry));
            Assert.AreEqual(2, entry.History.Count);
            Assert.AreEqual("open", entry.History[0].Value);
            Assert.AreEqual("locked", entry.History[1].Value);
            Assert.AreEqual("ajar", entry.Current.Value);
        }

        [Test]
        public void SemanticMemoryKeepsEqualAuthorityConflictUnresolvedWithoutSuperseding()
        {
            var memory = new SemanticMemoryStore();
            memory.Observe("door:west", "state", "open", "sensor_A",
                SemanticEvidenceKind.DirectObservation, 1.0f, 5);
            memory.Observe("door:west", "state", "closed", "sensor_B",
                SemanticEvidenceKind.DirectObservation, 1.0f, 5);

            Assert.IsFalse(memory.TryGet("door:west", "state", out _));
            Assert.IsTrue(memory.TryGetEntry("door:west", "state", out var entry));
            Assert.AreEqual(0, entry.History.Count);
            Assert.IsFalse(entry.Current.IsSuperseded);
            Assert.IsTrue(entry.HasConflict);
        }


        [Test]
        public void SemanticMemoryPreservesCompetingEvidenceWhenStrongerFactResolvesConflict()
        {
            var memory = new SemanticMemoryStore();
            memory.Observe("door:east", "state", "open", "witness_A",
                SemanticEvidenceKind.UnverifiedClaim, 0.35f, 1);
            memory.Observe("door:east", "state", "closed", "witness_B",
                SemanticEvidenceKind.UnverifiedClaim, 0.35f, 2);

            Assert.IsTrue(memory.TryGetEntry("door:east", "state", out var before));
            Assert.IsTrue(before.HasConflict);

            memory.Observe("door:east", "state", "open", "world_sensor",
                SemanticEvidenceKind.DirectObservation, 1.0f, 3);

            Assert.IsTrue(memory.TryGet("door:east", "state", out var current));
            Assert.AreEqual("open", current.Value);
            Assert.IsTrue(memory.TryGetEntry("door:east", "state", out var after));
            Assert.IsFalse(after.HasConflict);
            Assert.AreEqual(2, after.History.Count);
            Assert.AreEqual("witness_A", after.History[0].SourceId);
            Assert.AreEqual("witness_B", after.History[1].SourceId);
            Assert.IsFalse(after.History[0].IsSuperseded);
            Assert.IsTrue(after.History[1].IsSuperseded);
            Assert.IsNull(after.History[0].SupersededBySourceId);
            Assert.AreEqual("world_sensor", after.History[1].SupersededBySourceId);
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

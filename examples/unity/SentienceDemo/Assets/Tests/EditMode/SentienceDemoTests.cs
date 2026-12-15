// Copyright (c) 2026 ENTITY 8 / SENTIENCE Research. All rights reserved. See the package LICENSE.

using System;
using System.Reflection;
using System.Collections.Generic;
using NUnit.Framework;
using Sentience.CognitiveAI;
using Sentience.CognitiveAI.Integration;
using Sentience.CognitiveAI.Native;
using UnityEngine;
using UnityEngine.Events;

namespace Sentience.Demo.Tests
{
    public class SentienceDemoTests
    {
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

        [Test]
        public void PendingRegistryRejectsZeroAndDuplicateDecisionIds()
        {
            var registry = new SentiencePendingDecisionRegistry();
            var zero = new SentienceDecisionId();
            var id = new SentienceDecisionId { high = 1, low = 1 };

            Assert.IsFalse(registry.RegisterIssued(zero, 1));
            Assert.IsTrue(registry.RegisterIssued(id, 10));
            Assert.IsFalse(registry.RegisterIssued(id, 11));
            Assert.AreEqual(1, registry.Count);
            Assert.AreEqual(10UL, registry.Snapshot()[0].ObservationSequence);
        }

        [Test]
        public void PendingRegistryRequiresAcceptedBeforeNormalCompletion()
        {
            var registry = new SentiencePendingDecisionRegistry();
            var id = new SentienceDecisionId { high = 2, low = 3 };

            Assert.IsTrue(registry.RegisterIssued(id, 20));
            Assert.IsTrue(registry.TrySetAccepted(id));
            Assert.IsTrue(registry.TryResolveTerminal(
                id, SentienceAdapterFeedbackStatus.Completed));
            Assert.IsFalse(registry.Contains(id));
            Assert.AreEqual(0, registry.Count);
        }

        [Test]
        public void PendingRegistryCancellationMustEndInTerminalFeedback()
        {
            var registry = new SentiencePendingDecisionRegistry();
            var id = new SentienceDecisionId { high = 3, low = 4 };

            Assert.IsTrue(registry.RegisterIssued(id, 30));
            Assert.IsTrue(registry.TrySetCancelRequested(id));
            Assert.IsFalse(registry.TryResolveAccepted(id));
            Assert.IsTrue(registry.TryResolveTerminal(
                id, SentienceAdapterFeedbackStatus.Interrupted));
            Assert.IsFalse(registry.Contains(id));
        }

        [Test]
        public void PendingRegistryDoesNotTreatAcceptedAsTerminalFeedback()
        {
            var registry = new SentiencePendingDecisionRegistry();
            var id = new SentienceDecisionId { high = 4, low = 5 };

            Assert.IsTrue(registry.RegisterIssued(id, 40));
            Assert.IsFalse(registry.TryResolveTerminal(
                id, SentienceAdapterFeedbackStatus.Accepted));
            Assert.IsTrue(registry.Contains(id));
            Assert.AreEqual(1, registry.Count);
        }

        [Test]
        public void PendingRegistrySnapshotIsDetachedAndShutdownClearsPendingEntries()
        {
            var registry = new SentiencePendingDecisionRegistry();
            var id = new SentienceDecisionId { high = 5, low = 6 };
            Assert.IsTrue(registry.RegisterIssued(id, 50));

            SentiencePendingDecision[] snapshot = registry.Snapshot();
            snapshot[0].State = SentiencePendingDecisionState.Failed;
            Assert.AreEqual(
                SentiencePendingDecisionState.Issued,
                registry.Snapshot()[0].State);

            SentiencePendingDecision[] unresolved = registry.ResolveAllForShutdown();
            Assert.AreEqual(1, unresolved.Length);
            Assert.AreEqual(50UL, unresolved[0].ObservationSequence);
            Assert.AreEqual(0, registry.Count);
            Assert.IsFalse(registry.Contains(id));
        }

        [Test]
        public void PendingRegistryRejectsUnknownAndNonTerminalResolution()
        {
            var registry = new SentiencePendingDecisionRegistry();
            var unknown = new SentienceDecisionId { high = 9, low = 9 };

            Assert.IsFalse(registry.TryResolveTerminal(
                unknown, SentienceAdapterFeedbackStatus.Failed));
            Assert.IsFalse(registry.TryResolveAccepted(unknown));
            Assert.AreEqual(0, registry.Count);
        }
    }
}

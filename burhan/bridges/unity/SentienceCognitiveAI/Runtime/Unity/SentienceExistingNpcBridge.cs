// Copyright (c) 2026 Emad Koso. All rights reserved. SENTIENCE proprietary software; use and distribution require a separate written license.

using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using Sentience.CognitiveAI.Integration;
using Sentience.CognitiveAI.Native;
using UnityEngine;

namespace Sentience.CognitiveAI
{
    public sealed class SentienceExistingNpcBridge : MonoBehaviour
    {
        [SerializeField] private MonoBehaviour observationSourceComponent;
        [SerializeField] private MonoBehaviour actionExecutorComponent;
        [SerializeField] private SentienceConfig config;
        [SerializeField] private int seed;
        [SerializeField] private float tickIntervalSeconds = 0.15f;

        private readonly ConcurrentQueue<SentienceAdapterFeedback> _feedbackQueue =
            new ConcurrentQueue<SentienceAdapterFeedback>();
        private ISentienceBridgeAdapter _adapter;
        private readonly HashSet<SentienceDecisionId> _terminalFeedbackQueued =
            new HashSet<SentienceDecisionId>();
        private readonly object _feedbackGate = new object();
        private ISentienceObservationSource _observationSource;
        private ISentienceActionExecutor _actionExecutor;
        private readonly SentiencePendingDecisionRegistry _pendingDecisions =
            new SentiencePendingDecisionRegistry();
        private float _elapsed;
        private bool _shuttingDown;

        public bool CognitiveLayerAvailable => _adapter != null;
        public int PendingDecisionCount => _pendingDecisions.Count;
        public SentiencePendingDecision[] PendingDecisions => _pendingDecisions.Snapshot();

        private void Awake()
        {
            _observationSource = observationSourceComponent as ISentienceObservationSource;
            _actionExecutor = actionExecutorComponent as ISentienceActionExecutor;
            if (_observationSource == null || _actionExecutor == null)
            {
                Debug.LogError(
                    "SENTIENCE bridge needs an observation source and an action executor. " +
                    "The existing NPC components are left untouched.",
                    this);
                return;
            }

            float maxEnergy = config != null ? config.maxEnergy : 100.0f;
            // Keep default configuration managed: the native library may be absent on this platform.
            SentienceBudgetConfig budget = config != null
                ? config.ToNativeBudgetConfig()
                : SentienceNative.CreateDefaultBudgetConfig();
            SentienceAdapterConfig nativeConfig =
                SentienceAdapterConfig.Create((ulong)(uint)seed, maxEnergy, budget);
            SentienceAdapterStatus status;
            string error;
            SentienceUniversalAdapter nativeAdapter;
            if (!SentienceUniversalAdapter.TryCreate(
                    nativeConfig, out nativeAdapter, out status, out error))
            {
                Debug.LogWarning(
                    "[BURHAN] Native adapter NOT loaded (" + status + "): " + error +
                    ". This bridge has no managed-brain movement fallback; cognition is disabled " +
                    "and the existing NPC remains under its original game systems.",
                    this);
            }
            else
            {
                _adapter = nativeAdapter;
                Debug.Log("[BURHAN] Native adapter loaded successfully. ABI-compatible native cognition is active.", this);
            }
        }

        private void Update()
        {
            Tick(Time.deltaTime);
        }

        private void Tick(float deltaTime)
        {
            DrainFeedback();
            if (_adapter == null || _observationSource == null || _actionExecutor == null)
                return;

            _elapsed += deltaTime;
            if (_elapsed < Mathf.Max(0.01f, tickIntervalSeconds)) return;
            _elapsed = 0.0f;

            SentienceObservationFrame frame;
            if (!_observationSource.TryCapture(out frame) || frame == null)
            {
                Debug.LogWarning("[BURHAN] Observation source rejected capture or returned a null frame; this tick produced no decision.", this);
                return;
            }

            SentienceAdapterStatus status = _adapter.Observe(
                frame.Sequence, frame.World, frame.Cells, frame.HasCause, frame.CausedBy);
            if (status != SentienceAdapterStatus.Ok)
            {
                Debug.LogError("SENTIENCE observation rejected: " + status, this);
                return;
            }

            SentienceAdapterDecision decision;
            status = _adapter.Decide(out decision);
            if (status != SentienceAdapterStatus.Ok)
            {
                Debug.LogError("SENTIENCE decision failed: " + status, this);
                return;
            }

            if (!_pendingDecisions.RegisterIssued(
                    decision.decision_id, decision.observation_sequence))
            {
                Debug.LogError(
                    "SENTIENCE returned a duplicate or invalid decision ID.", this);
                return;
            }

            if (decision.has_superseded_decision != 0)
                RequestCancellation(decision.supersedes_decision_id);

            var request = new SentienceActionRequest
            {
                DecisionId = decision.decision_id,
                Action = decision.command.action,
                TargetX = decision.command.target_x,
                TargetY = decision.command.target_y,
                HasTarget = decision.command.has_target != 0,
                Confidence = decision.command.confidence,
                Uncertainty = decision.command.uncertainty
            };

            Debug.Log("[BURHAN] Native decision tick: action=" + request.Action
                + "; hasTarget=" + request.HasTarget + "; target=(" + request.TargetX + "," + request.TargetY
                + "); decision=" + request.DecisionId.high + ":" + request.DecisionId.low, this);

            try
            {
                SentienceAdapterFeedbackStatus initialResult =
                    _actionExecutor.Submit(request);
                Debug.Log("[BURHAN] Action executor result=" + initialResult
                    + "; action=" + request.Action + "; target=(" + request.TargetX + "," + request.TargetY + ")", this);
                if (initialResult < SentienceAdapterFeedbackStatus.Accepted ||
                    initialResult > SentienceAdapterFeedbackStatus.Failed)
                {
                    Debug.LogError("Game executor returned an invalid feedback status.", this);
                    EnqueueFeedback(request.DecisionId, SentienceAdapterFeedbackStatus.Failed);
                    return;
                }
                EnqueueFeedback(request.DecisionId, initialResult);
            }
            catch (Exception ex)
            {
                Debug.LogException(ex, this);
                EnqueueFeedback(request.DecisionId, SentienceAdapterFeedbackStatus.Failed);
            }
        }

        private void RequestCancellation(SentienceDecisionId decisionId)
        {
            SentienceAdapterStatus status = _adapter.RequestCancel(decisionId);
            if (status != SentienceAdapterStatus.Ok)
            {
                Debug.LogWarning("SENTIENCE cancel request rejected: " + status, this);
                return;
            }
            if (!_pendingDecisions.TrySetCancelRequested(decisionId))
            {
                Debug.LogWarning(
                    "SENTIENCE cancellation could not update the pending registry.", this);
            }

            try
            {
                if (!_actionExecutor.TryCancel(decisionId))
                    Debug.LogWarning("Game executor did not confirm cancellation request.", this);
            }
            catch (Exception ex)
            {
                Debug.LogException(ex, this);
                EnqueueFeedback(decisionId, SentienceAdapterFeedbackStatus.Failed);
            }
        }

        private void EnqueueFeedback(
            SentienceDecisionId decisionId,
            SentienceAdapterFeedbackStatus status)
        {
            if (_shuttingDown) return;
            bool terminal = status != SentienceAdapterFeedbackStatus.Accepted;
            if (terminal)
            {
                lock (_feedbackGate)
                {
                    if (!_pendingDecisions.Contains(decisionId) ||
                        !_terminalFeedbackQueued.Add(decisionId))
                        return;
                }
            }
            _feedbackQueue.Enqueue(new SentienceAdapterFeedback
            {
                struct_size = (uint)System.Runtime.InteropServices.Marshal.SizeOf(
                    typeof(SentienceAdapterFeedback)),
                abi_major = 1,
                decision_id = decisionId,
                status = (uint)status
            });
        }

        private void DrainFeedback()
        {
            if (_adapter == null) return;
            SentienceAdapterFeedback feedback;
            while (_feedbackQueue.TryDequeue(out feedback))
            {
                SentienceAdapterStatus status = _adapter.ReportFeedback(
                    feedback.decision_id,
                    (SentienceAdapterFeedbackStatus)feedback.status);
                if (status != SentienceAdapterStatus.Ok)
                {
                    Debug.LogWarning("SENTIENCE feedback rejected: " + status, this);
                    continue;
                }

                SentienceAdapterFeedbackStatus result =
                    (SentienceAdapterFeedbackStatus)feedback.status;
                if (result == SentienceAdapterFeedbackStatus.Accepted)
                    _pendingDecisions.TryResolveAccepted(feedback.decision_id);
                else
                {
                    _pendingDecisions.TryResolveTerminal(feedback.decision_id, result);
                    lock (_feedbackGate)
                        _terminalFeedbackQueued.Remove(feedback.decision_id);
                }
            }
        }

        public bool TrySaveCognitiveState(out byte[] state)
        {
            state = null;
            if (_adapter == null) return false;
            SentienceAdapterStatus status = _adapter.Save(out state);
            if (status != SentienceAdapterStatus.Ok)
            {
                Debug.LogError("SENTIENCE state save failed: " + status, this);
                return false;
            }
            return true;
        }

        public bool TryRestoreCognitiveState(byte[] state)
        {
            SentienceUniversalAdapter restored;
            SentienceAdapterStatus status;
            try
            {
                if (!SentienceUniversalAdapter.TryLoad(state, out restored, out status))
                {
                    Debug.LogError("SENTIENCE state restore failed: " + status, this);
                    return false;
                }
            }
            catch (Exception ex)
            {
                Debug.LogException(ex, this);
                return false;
            }

            _adapter?.Dispose();
            _adapter = restored;
            return true;
        }

        public void ReportExecutionFeedback(
            SentienceDecisionId decisionId,
            SentienceAdapterFeedbackStatus terminalStatus)
        {
            if (terminalStatus < SentienceAdapterFeedbackStatus.Rejected ||
                terminalStatus > SentienceAdapterFeedbackStatus.Failed)
            {
                Debug.LogError(
                    "Only a terminal game execution result can be reported here.",
                    this);
                return;
            }
            if (!_pendingDecisions.Contains(decisionId))
            {
                Debug.LogWarning(
                    "Ignoring late or unknown SENTIENCE execution feedback.", this);
                return;
            }
            EnqueueFeedback(decisionId, terminalStatus);
        }

        public void DetachCognitiveLayer()
        {
            if (_adapter == null) return;
            _shuttingDown = true;

            SentiencePendingDecision[] unresolved =
                _pendingDecisions.ResolveAllForShutdown();
            foreach (SentiencePendingDecision entry in unresolved)
            {
                SentienceAdapterStatus status = _adapter.ReportFeedback(
                    entry.DecisionId,
                    SentienceAdapterFeedbackStatus.Interrupted);
                if (status != SentienceAdapterStatus.Ok)
                {
                    Debug.LogWarning(
                        "SENTIENCE could not mark pending decision interrupted during shutdown: " +
                        status, this);
                }
            }

            _adapter.Dispose();
            _adapter = null;
            while (_feedbackQueue.TryDequeue(out _)) { }
        }

        private void OnDestroy()
        {
            DetachCognitiveLayer();
        }
    }
}

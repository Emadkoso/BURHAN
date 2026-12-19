// Copyright (c) 2026 Emad Koso. All rights reserved. BURHAN proprietary software; use and distribution require a separate written license.

using System;
using System.Collections.Concurrent;
using Burhan.CognitiveAI.Integration;
using Burhan.CognitiveAI.Native;
using UnityEngine;

namespace Burhan.CognitiveAI
{
    public sealed class BurhanExistingNpcBridge : MonoBehaviour
    {
        [SerializeField] private MonoBehaviour observationSourceComponent;
        [SerializeField] private MonoBehaviour actionExecutorComponent;
        [SerializeField] private BurhanConfig config;
        [SerializeField] private int seed;
        [SerializeField] private float tickIntervalSeconds = 0.15f;

        private readonly ConcurrentQueue<BurhanAdapterFeedback> _feedbackQueue =
            new ConcurrentQueue<BurhanAdapterFeedback>();
        private BurhanUniversalAdapter _adapter;
        private IBurhanObservationSource _observationSource;
        private IBurhanActionExecutor _actionExecutor;
        private readonly BurhanPendingDecisionRegistry _pendingDecisions =
            new BurhanPendingDecisionRegistry();
        private float _elapsed;
        private bool _shuttingDown;

        public bool CognitiveLayerAvailable => _adapter != null;
        public int PendingDecisionCount => _pendingDecisions.Count;
        public BurhanPendingDecision[] PendingDecisions => _pendingDecisions.Snapshot();

        private void Awake()
        {
            _observationSource = observationSourceComponent as IBurhanObservationSource;
            _actionExecutor = actionExecutorComponent as IBurhanActionExecutor;
            if (_observationSource == null || _actionExecutor == null)
            {
                Debug.LogError(
                    "BURHAN bridge needs an observation source and an action executor. " +
                    "The existing NPC components are left untouched.",
                    this);
                return;
            }

            float maxEnergy = config != null ? config.maxEnergy : 100.0f;
            // Keep default configuration managed: the native library may be absent on this platform.
            BurhanBudgetConfig budget = config != null
                ? config.ToNativeBudgetConfig()
                : BurhanNative.CreateDefaultBudgetConfig();
            BurhanAdapterConfig nativeConfig =
                BurhanAdapterConfig.Create((ulong)(uint)seed, maxEnergy, budget);
            BurhanAdapterStatus status;
            string error;
            if (!BurhanUniversalAdapter.TryCreate(
                    nativeConfig, out _adapter, out status, out error))
            {
                Debug.LogWarning(
                    "BURHAN cognitive layer unavailable (" + status + "): " + error +
                    ". The existing NPC remains under its original game systems.",
                    this);
            }
        }

        private void Update()
        {
            DrainFeedback();
            if (_adapter == null || _observationSource == null || _actionExecutor == null)
                return;

            _elapsed += Time.deltaTime;
            if (_elapsed < Mathf.Max(0.01f, tickIntervalSeconds)) return;
            _elapsed = 0.0f;

            BurhanObservationFrame frame;
            if (!_observationSource.TryCapture(out frame) || frame == null)
                return;

            BurhanAdapterStatus status = _adapter.Observe(
                frame.Sequence, frame.World, frame.Cells, frame.HasCause, frame.CausedBy);
            if (status != BurhanAdapterStatus.Ok)
            {
                Debug.LogError("BURHAN observation rejected: " + status, this);
                return;
            }

            BurhanAdapterDecision decision;
            status = _adapter.Decide(out decision);
            if (status != BurhanAdapterStatus.Ok)
            {
                Debug.LogError("BURHAN decision failed: " + status, this);
                return;
            }

            if (!_pendingDecisions.RegisterIssued(
                    decision.decision_id, decision.observation_sequence))
            {
                Debug.LogError(
                    "BURHAN returned a duplicate or invalid decision ID.", this);
                return;
            }

            if (decision.has_superseded_decision != 0)
                RequestCancellation(decision.supersedes_decision_id);

            var request = new BurhanActionRequest
            {
                DecisionId = decision.decision_id,
                Action = decision.command.action,
                TargetX = decision.command.target_x,
                TargetY = decision.command.target_y,
                HasTarget = decision.command.has_target != 0,
                Confidence = decision.command.confidence,
                Uncertainty = decision.command.uncertainty
            };

            try
            {
                BurhanAdapterFeedbackStatus initialResult =
                    _actionExecutor.Submit(request);
                if (initialResult < BurhanAdapterFeedbackStatus.Accepted ||
                    initialResult > BurhanAdapterFeedbackStatus.Failed)
                {
                    Debug.LogError("Game executor returned an invalid feedback status.", this);
                    EnqueueFeedback(request.DecisionId, BurhanAdapterFeedbackStatus.Failed);
                    return;
                }
                EnqueueFeedback(request.DecisionId, initialResult);
            }
            catch (Exception ex)
            {
                Debug.LogException(ex, this);
                EnqueueFeedback(request.DecisionId, BurhanAdapterFeedbackStatus.Failed);
            }
        }

        private void RequestCancellation(BurhanDecisionId decisionId)
        {
            BurhanAdapterStatus status = _adapter.RequestCancel(decisionId);
            if (status != BurhanAdapterStatus.Ok)
            {
                Debug.LogWarning("BURHAN cancel request rejected: " + status, this);
                return;
            }
            if (!_pendingDecisions.TrySetCancelRequested(decisionId))
            {
                Debug.LogWarning(
                    "BURHAN cancellation could not update the pending registry.", this);
            }

            try
            {
                if (!_actionExecutor.TryCancel(decisionId))
                    Debug.LogWarning("Game executor did not confirm cancellation request.", this);
            }
            catch (Exception ex)
            {
                Debug.LogException(ex, this);
                EnqueueFeedback(decisionId, BurhanAdapterFeedbackStatus.Failed);
            }
        }

        private void EnqueueFeedback(
            BurhanDecisionId decisionId,
            BurhanAdapterFeedbackStatus status)
        {
            if (_shuttingDown) return;
            _feedbackQueue.Enqueue(new BurhanAdapterFeedback
            {
                struct_size = (uint)System.Runtime.InteropServices.Marshal.SizeOf(
                    typeof(BurhanAdapterFeedback)),
                abi_major = 1,
                decision_id = decisionId,
                status = (uint)status
            });
        }

        private void DrainFeedback()
        {
            if (_adapter == null) return;
            BurhanAdapterFeedback feedback;
            while (_feedbackQueue.TryDequeue(out feedback))
            {
                BurhanAdapterStatus status = _adapter.ReportFeedback(
                    feedback.decision_id,
                    (BurhanAdapterFeedbackStatus)feedback.status);
                if (status != BurhanAdapterStatus.Ok)
                {
                    Debug.LogWarning("BURHAN feedback rejected: " + status, this);
                    continue;
                }

                BurhanAdapterFeedbackStatus result =
                    (BurhanAdapterFeedbackStatus)feedback.status;
                if (result == BurhanAdapterFeedbackStatus.Accepted)
                    _pendingDecisions.TryResolveAccepted(feedback.decision_id);
                else
                    _pendingDecisions.TryResolveTerminal(feedback.decision_id, result);
            }
        }

        public bool TrySaveCognitiveState(out byte[] state)
        {
            state = null;
            if (_adapter == null) return false;
            BurhanAdapterStatus status = _adapter.Save(out state);
            if (status != BurhanAdapterStatus.Ok)
            {
                Debug.LogError("BURHAN state save failed: " + status, this);
                return false;
            }
            return true;
        }

        public bool TryRestoreCognitiveState(byte[] state)
        {
            BurhanUniversalAdapter restored;
            BurhanAdapterStatus status;
            try
            {
                if (!BurhanUniversalAdapter.TryLoad(state, out restored, out status))
                {
                    Debug.LogError("BURHAN state restore failed: " + status, this);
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
            BurhanDecisionId decisionId,
            BurhanAdapterFeedbackStatus terminalStatus)
        {
            if (terminalStatus < BurhanAdapterFeedbackStatus.Rejected ||
                terminalStatus > BurhanAdapterFeedbackStatus.Failed)
            {
                Debug.LogError(
                    "Only a terminal game execution result can be reported here.",
                    this);
                return;
            }
            if (!_pendingDecisions.Contains(decisionId))
            {
                Debug.LogWarning(
                    "Ignoring late or unknown BURHAN execution feedback.", this);
                return;
            }
            EnqueueFeedback(decisionId, terminalStatus);
        }

        public void DetachCognitiveLayer()
        {
            if (_adapter == null) return;
            _shuttingDown = true;

            BurhanPendingDecision[] unresolved =
                _pendingDecisions.ResolveAllForShutdown();
            foreach (BurhanPendingDecision entry in unresolved)
            {
                BurhanAdapterStatus status = _adapter.ReportFeedback(
                    entry.DecisionId,
                    BurhanAdapterFeedbackStatus.Interrupted);
                if (status != BurhanAdapterStatus.Ok)
                {
                    Debug.LogWarning(
                        "BURHAN could not mark pending decision interrupted during shutdown: " +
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

using System;
using System.Collections.Generic;
using Sentience.CognitiveAI;
using Sentience.CognitiveAI.Integration;
using Sentience.CognitiveAI.Native;
using UnityEngine;
using UnityEngine.AI;
using UnityEngine.Events;

namespace Sentience.Demo
{
    [DisallowMultipleComponent]
    [RequireComponent(typeof(NavMeshAgent))]
    public sealed class SentienceExistingNpcNavMeshExecutor : MonoBehaviour,
        ISentienceActionExecutor
    {
        [SerializeField] private SentienceExistingNpcBridge bridge;
        [SerializeField] private float worldUnitsPerGridCell = 1.0f;
        [SerializeField] private float completionDistance = 0.35f;
        [SerializeField] private UnityEvent onInteract;

        private readonly HashSet<UnityAction> _runtimeInteractHandlers =
            new HashSet<UnityAction>();

        private NavMeshAgent _agent;
        private SentienceDecisionId _pendingId;
        private bool _hasPending;
        private bool _cancelled;
        private const float NoProgressTimeoutSeconds = 1.5f;
        private const float TotalExecutionTimeoutSeconds = 8f;
        private Vector3 _lastProgressPosition;
        private float _lastProgressRemaining = float.PositiveInfinity;
        private float _pendingStartedAt;
        private float _lastProgressAt;

        private void Awake()
        {
            _agent = GetComponent<NavMeshAgent>();
            if (bridge == null)
                Debug.LogWarning("[BURHAN] Existing-NPC NavMesh executor has no bridge reference; physical movement may occur, but execution feedback cannot be returned to the brain.", this);
        }

        public SentienceAdapterFeedbackStatus Submit(
            SentienceActionRequest request)
        {
            if (_hasPending)
            {
                Debug.LogWarning("[BURHAN] Existing-NPC executor rejected a new action because a previous movement is still pending.", this);
                return SentienceAdapterFeedbackStatus.Rejected;
            }
            if (_agent == null || !_agent.enabled || !_agent.isOnNavMesh)
            {
                Debug.LogWarning("[BURHAN] Existing-NPC executor rejected action: NavMeshAgent missing, disabled, or off NavMesh.", this);
                return SentienceAdapterFeedbackStatus.Rejected;
            }

            Vector3 destination = transform.position;
            switch ((SentienceActionType)request.Action)
            {
                case SentienceActionType.MoveN:
                    destination += Vector3.forward * Mathf.Max(0.01f, worldUnitsPerGridCell);
                    break;
                case SentienceActionType.MoveS:
                    destination += Vector3.back * Mathf.Max(0.01f, worldUnitsPerGridCell);
                    break;
                case SentienceActionType.MoveE:
                    destination += Vector3.right * Mathf.Max(0.01f, worldUnitsPerGridCell);
                    break;
                case SentienceActionType.MoveW:
                    destination += Vector3.left * Mathf.Max(0.01f, worldUnitsPerGridCell);
                    break;
                case SentienceActionType.Wait:
                    _agent.ResetPath();
                    return SentienceAdapterFeedbackStatus.Completed;
                case SentienceActionType.Interact:
                    if (onInteract == null ||
                        (onInteract.GetPersistentEventCount() == 0 &&
                         _runtimeInteractHandlers.Count == 0))
                    {
                        Debug.LogWarning("[BURHAN] Existing-NPC executor rejected Interact: no interaction handler is assigned.", this);
                        return SentienceAdapterFeedbackStatus.Rejected;
                    }

                    try
                    {
                        onInteract.Invoke();
                        return SentienceAdapterFeedbackStatus.Completed;
                    }
                    catch (Exception ex)
                    {
                        Debug.LogException(ex, this);
                        return SentienceAdapterFeedbackStatus.Failed;
                    }
                default:
                    Debug.LogWarning("[BURHAN] Existing-NPC executor rejected unsupported action=" + request.Action, this);
                    return SentienceAdapterFeedbackStatus.Rejected;
            }

            NavMeshPath path = new NavMeshPath();
            bool calculated = _agent.CalculatePath(destination, path);
            if (!calculated || path.status != NavMeshPathStatus.PathComplete)
            {
                Debug.LogWarning("[BURHAN] Existing-NPC executor rejected target=" + destination.ToString("F2")
                    + "; CalculatePath=" + calculated + "; pathStatus=" + path.status, this);
                return SentienceAdapterFeedbackStatus.Rejected;
            }

            bool accepted = _agent.SetDestination(destination);
            Debug.Log("[BURHAN] Existing-NPC NavMeshAgent.SetDestination returned " + accepted
                + "; target=" + destination.ToString("F2"), this);
            if (!accepted)
            {
                Debug.LogWarning("[BURHAN] Existing-NPC executor rejected destination because SetDestination returned false.", this);
                return SentienceAdapterFeedbackStatus.Rejected;
            }

            _pendingId = request.DecisionId;
            _hasPending = true;
            _cancelled = false;
            _pendingStartedAt = Time.time;
            _lastProgressAt = Time.time;
            _lastProgressPosition = transform.position;
            _lastProgressRemaining = float.PositiveInfinity;
            Debug.Log("[BURHAN] Existing-NPC movement accepted: decision="
                + _pendingId.high + ":" + _pendingId.low + "; target=" + destination.ToString("F2"), this);
            return SentienceAdapterFeedbackStatus.Accepted;
        }

        /// <summary>
        /// Registers game-specific interaction logic at runtime. The handler is
        /// invoked only when the brain submits an Interact action.
        /// </summary>
        public void RegisterInteractHandler(UnityAction handler)
        {
            if (handler == null) throw new ArgumentNullException(nameof(handler));
            if (onInteract == null) onInteract = new UnityEvent();
            if (_runtimeInteractHandlers.Add(handler))
                onInteract.AddListener(handler);
        }

        /// <summary>
        /// Unregisters a runtime interaction handler. Returns false when the
        /// handler was not registered, making repeated cleanup safe.
        /// </summary>
        public bool UnregisterInteractHandler(UnityAction handler)
        {
            if (handler == null) return false;
            if (!_runtimeInteractHandlers.Remove(handler)) return false;
            if (onInteract != null) onInteract.RemoveListener(handler);
            return true;
        }

        private void OnDestroy()
        {
            if (onInteract == null) return;
            foreach (UnityAction handler in _runtimeInteractHandlers)
                onInteract.RemoveListener(handler);
            _runtimeInteractHandlers.Clear();
        }

        public bool TryCancel(SentienceDecisionId decisionId)
        {
            if (!_hasPending || !_pendingId.Equals(decisionId))
            {
                Debug.LogWarning("[BURHAN] Existing-NPC executor could not cancel unknown/non-pending decision "
                    + decisionId.high + ":" + decisionId.low, this);
                return false;
            }
            _cancelled = true;
            if (_agent != null && _agent.enabled && _agent.isOnNavMesh)
                _agent.ResetPath();
            else
                Debug.LogWarning("[BURHAN] Cancellation cleared the pending decision, but the NavMeshAgent was unavailable/off-mesh for ResetPath.", this);
            if (bridge != null)
            {
                bridge.ReportExecutionFeedback(
                    decisionId, SentienceAdapterFeedbackStatus.Interrupted);
            }
            _hasPending = false;
            return true;
        }

        private void Update()
        {
            if (!_hasPending || _cancelled) return;

            if (_agent == null || !_agent.enabled)
            {
                FailPending("agent_missing_or_disabled");
                return;
            }
            if (!_agent.isOnNavMesh)
            {
                FailPending("agent_left_navmesh_after_acceptance");
                return;
            }
            if (Time.time - _pendingStartedAt > TotalExecutionTimeoutSeconds)
            {
                FailPending("total_execution_timeout");
                return;
            }
            if (_agent.pathPending)
            {
                if (Time.time - _lastProgressAt > NoProgressTimeoutSeconds)
                    FailPending("path_pending_without_progress");
                return;
            }

            if (!_agent.hasPath || _agent.pathStatus != NavMeshPathStatus.PathComplete)
            {
                FailPending("path_missing_or_incomplete; hasPath=" + _agent.hasPath
                    + "; pathStatus=" + _agent.pathStatus);
                return;
            }

            float remaining = _agent.remainingDistance;
            if (float.IsNaN(remaining) || float.IsInfinity(remaining))
            {
                FailPending("remaining_distance_invalid");
                return;
            }

            bool moved = Vector3.Distance(transform.position, _lastProgressPosition) > 0.04f;
            bool distanceReduced = remaining + 0.04f < _lastProgressRemaining;
            if (moved || distanceReduced)
            {
                _lastProgressPosition = transform.position;
                _lastProgressRemaining = remaining;
                _lastProgressAt = Time.time;
            }
            else if (Time.time - _lastProgressAt > NoProgressTimeoutSeconds)
            {
                FailPending("no_physical_progress; remaining=" + remaining.ToString("F2")
                    + "; velocity=" + _agent.velocity.magnitude.ToString("F2"));
                return;
            }

            if (remaining <= Mathf.Max(0.01f, completionDistance))
            {
                Debug.Log("[BURHAN] Existing-NPC movement completed: target reached; remaining="
                    + remaining.ToString("F2"), this);
                if (bridge != null)
                    bridge.ReportExecutionFeedback(
                        _pendingId, SentienceAdapterFeedbackStatus.Completed);
                _hasPending = false;
            }
        }

        private void FailPending(string reason)
        {
            Debug.LogWarning("[BURHAN] Existing-NPC movement failed: " + reason, this);
            if (bridge != null)
                bridge.ReportExecutionFeedback(
                    _pendingId, SentienceAdapterFeedbackStatus.Failed);
            _hasPending = false;
        }
    }
}

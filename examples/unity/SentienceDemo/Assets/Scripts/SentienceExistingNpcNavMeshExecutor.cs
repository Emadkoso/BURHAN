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

        private void Awake()
        {
            _agent = GetComponent<NavMeshAgent>();
        }

        public SentienceAdapterFeedbackStatus Submit(
            SentienceActionRequest request)
        {
            if (_agent == null || !_agent.isOnNavMesh)
            {
                Debug.LogWarning("[BURHAN] Existing-NPC executor rejected action: NavMeshAgent missing or off NavMesh.", this);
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
                    catch (Exception)
                    {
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
            if (!_hasPending || !_pendingId.Equals(decisionId)) return false;
            _cancelled = true;
            _agent.ResetPath();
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
            if (!_hasPending || _cancelled || _agent == null ||
                !_agent.isOnNavMesh || _agent.pathPending)
                return;

            if (!_agent.hasPath || _agent.pathStatus != NavMeshPathStatus.PathComplete)
            {
                Debug.LogWarning("[BURHAN] Existing-NPC movement failed: hasPath=" + _agent.hasPath
                    + "; pathStatus=" + _agent.pathStatus, this);
                if (bridge != null)
                {
                    bridge.ReportExecutionFeedback(
                        _pendingId, SentienceAdapterFeedbackStatus.Failed);
                }
                _hasPending = false;
                return;
            }

            if (_agent.remainingDistance <= Mathf.Max(0.01f, completionDistance))
            {
                if (bridge != null)
                {
                    bridge.ReportExecutionFeedback(
                        _pendingId, SentienceAdapterFeedbackStatus.Completed);
                }
                _hasPending = false;
            }
        }
    }
}

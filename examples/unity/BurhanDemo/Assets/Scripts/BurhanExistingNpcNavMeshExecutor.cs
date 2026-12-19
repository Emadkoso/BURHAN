using System;
using System.Collections.Generic;
using Burhan.CognitiveAI;
using Burhan.CognitiveAI.Integration;
using Burhan.CognitiveAI.Native;
using UnityEngine;
using UnityEngine.AI;
using UnityEngine.Events;

namespace Burhan.Demo
{
    [DisallowMultipleComponent]
    [RequireComponent(typeof(NavMeshAgent))]
    public sealed class BurhanExistingNpcNavMeshExecutor : MonoBehaviour,
        IBurhanActionExecutor
    {
        [SerializeField] private BurhanExistingNpcBridge bridge;
        [SerializeField] private float worldUnitsPerGridCell = 1.0f;
        [SerializeField] private float completionDistance = 0.35f;
        [SerializeField] private UnityEvent onInteract;

        private readonly HashSet<UnityAction> _runtimeInteractHandlers =
            new HashSet<UnityAction>();

        private NavMeshAgent _agent;
        private BurhanDecisionId _pendingId;
        private bool _hasPending;
        private bool _cancelled;

        private void Awake()
        {
            _agent = GetComponent<NavMeshAgent>();
        }

        public BurhanAdapterFeedbackStatus Submit(
            BurhanActionRequest request)
        {
            if (_agent == null || !_agent.isOnNavMesh) return
                BurhanAdapterFeedbackStatus.Rejected;

            Vector3 destination = transform.position;
            switch ((BurhanActionType)request.Action)
            {
                case BurhanActionType.MoveN:
                    destination += Vector3.forward * Mathf.Max(0.01f, worldUnitsPerGridCell);
                    break;
                case BurhanActionType.MoveS:
                    destination += Vector3.back * Mathf.Max(0.01f, worldUnitsPerGridCell);
                    break;
                case BurhanActionType.MoveE:
                    destination += Vector3.right * Mathf.Max(0.01f, worldUnitsPerGridCell);
                    break;
                case BurhanActionType.MoveW:
                    destination += Vector3.left * Mathf.Max(0.01f, worldUnitsPerGridCell);
                    break;
                case BurhanActionType.Wait:
                    _agent.ResetPath();
                    return BurhanAdapterFeedbackStatus.Completed;
                case BurhanActionType.Interact:
                    if (onInteract == null ||
                        (onInteract.GetPersistentEventCount() == 0 &&
                         _runtimeInteractHandlers.Count == 0))
                        return BurhanAdapterFeedbackStatus.Rejected;

                    try
                    {
                        onInteract.Invoke();
                        return BurhanAdapterFeedbackStatus.Completed;
                    }
                    catch (Exception)
                    {
                        return BurhanAdapterFeedbackStatus.Failed;
                    }
                default:
                    return BurhanAdapterFeedbackStatus.Rejected;
            }

            NavMeshPath path = new NavMeshPath();
            if (!_agent.CalculatePath(destination, path) ||
                path.status != NavMeshPathStatus.PathComplete)
                return BurhanAdapterFeedbackStatus.Rejected;

            if (!_agent.SetDestination(destination))
                return BurhanAdapterFeedbackStatus.Rejected;

            _pendingId = request.DecisionId;
            _hasPending = true;
            _cancelled = false;
            return BurhanAdapterFeedbackStatus.Accepted;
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

        public bool TryCancel(BurhanDecisionId decisionId)
        {
            if (!_hasPending || !_pendingId.Equals(decisionId)) return false;
            _cancelled = true;
            _agent.ResetPath();
            if (bridge != null)
            {
                bridge.ReportExecutionFeedback(
                    decisionId, BurhanAdapterFeedbackStatus.Interrupted);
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
                if (bridge != null)
                {
                    bridge.ReportExecutionFeedback(
                        _pendingId, BurhanAdapterFeedbackStatus.Failed);
                }
                _hasPending = false;
                return;
            }

            if (_agent.remainingDistance <= Mathf.Max(0.01f, completionDistance))
            {
                if (bridge != null)
                {
                    bridge.ReportExecutionFeedback(
                        _pendingId, BurhanAdapterFeedbackStatus.Completed);
                }
                _hasPending = false;
            }
        }
    }
}

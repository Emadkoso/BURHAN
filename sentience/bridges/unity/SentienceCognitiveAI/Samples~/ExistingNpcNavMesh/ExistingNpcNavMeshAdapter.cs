// Copyright (c) 2026 Emad Koso. All rights reserved. SENTIENCE proprietary software; use and distribution require a separate written license.
//
// Sample adapter: demonstrates the complete observation -> decision -> NavMesh execution
// -> terminal feedback loop for an existing Unity NPC. Import this sample into a project
// only after the SENTIENCE package itself has been installed.

using System;
using Sentience.CognitiveAI.Integration;
using Sentience.CognitiveAI.Native;
using UnityEngine;
using UnityEngine.AI;

namespace Sentience.CognitiveAI.Samples
{
    [DisallowMultipleComponent]
    [RequireComponent(typeof(NavMeshAgent))]
    public sealed class ExistingNpcNavMeshAdapter : MonoBehaviour,
        ISentienceObservationSource, ISentienceActionExecutor
    {
        [Header("SENTIENCE")]
        [SerializeField] private SentienceExistingNpcBridge bridge;
        [SerializeField, Min(1)] private int visionRadius = 4;
        [SerializeField, Min(0.1f)] private float cellSize = 1f;
        [SerializeField, Min(0.1f)] private float energy = 100f;
        [SerializeField, Min(0.1f)] private float maxEnergy = 100f;

        [Header("World")]
        [SerializeField] private Transform goal;
        [SerializeField] private LayerMask obstacleLayers;
        [SerializeField] private LayerMask hazardLayers;
        [SerializeField, Min(0.05f)] private float cellProbeRadius = 0.2f;
        [SerializeField, Min(0.05f)] private float executionTimeoutSeconds = 12f;

        private NavMeshAgent _agent;
        private ulong _sequence;
        private SentienceDecisionId _pendingId;
        private bool _hasPending;
        private float _pendingSince;
        private byte _lastEvent;
        private float _lastDamage;
        private bool _goalReached;

        private void Awake()
        {
            _agent = GetComponent<NavMeshAgent>();
            maxEnergy = Mathf.Max(0.1f, maxEnergy);
            energy = Mathf.Clamp(energy, 0f, maxEnergy);
            visionRadius = Mathf.Max(1, visionRadius);
            cellSize = Mathf.Max(0.1f, cellSize);
            if (bridge == null)
                Debug.LogError("Assign the SentienceExistingNpcBridge on this NPC.", this);
        }

        private void Update()
        {
            if (!_hasPending) return;
            if (Time.time - _pendingSince > executionTimeoutSeconds)
            {
                FinishPending(SentienceAdapterFeedbackStatus.Failed, SentienceEventType.Blocked);
                return;
            }

            if (_agent == null || !_agent.isOnNavMesh || _agent.pathPending) return;
            if (_agent.pathStatus == NavMeshPathStatus.PathInvalid ||
                _agent.pathStatus == NavMeshPathStatus.PathPartial || !_agent.hasPath)
            {
                FinishPending(SentienceAdapterFeedbackStatus.Failed, SentienceEventType.Blocked);
                return;
            }

            if (_agent.remainingDistance <= Mathf.Max(_agent.stoppingDistance, 0.05f))
            {
                bool reachedGoal = goal != null &&
                    Vector3.Distance(transform.position, goal.position) <= Mathf.Max(cellSize * 0.5f, 0.2f);
                bool reachedHazard = Physics.CheckSphere(
                    transform.position, cellProbeRadius, hazardLayers);
                _goalReached = reachedGoal;
                if (reachedHazard)
                {
                    _lastDamage = 5f;
                    energy = Mathf.Max(0f, energy - _lastDamage);
                }
                FinishPending(
                    SentienceAdapterFeedbackStatus.Completed,
                    reachedGoal ? SentienceEventType.GoalReached :
                    reachedHazard ? SentienceEventType.Hazard : SentienceEventType.Moved);
            }
        }

        public bool TryCapture(out SentienceObservationFrame frame)
        {
            frame = null;
            if (_agent == null || !_agent.isOnNavMesh || _goalReached) return false;

            int centerX = WorldToGrid(transform.position.x);
            int centerY = WorldToGrid(transform.position.z);
            bool hasGoal = goal != null;
            int goalX = hasGoal ? WorldToGrid(goal.position.x) : 0;
            int goalY = hasGoal ? WorldToGrid(goal.position.z) : 0;
            int diameter = visionRadius * 2 + 1;
            var cells = new SentienceCellInput[diameter * diameter];
            int index = 0;

            for (int dx = -visionRadius; dx <= visionRadius; dx++)
            {
                for (int dy = -visionRadius; dy <= visionRadius; dy++)
                {
                    int x = centerX + dx;
                    int y = centerY + dy;
                    Vector3 sample = GridToWorld(x, y);
                    bool hazard = Physics.CheckSphere(sample, cellProbeRadius, hazardLayers);
                    bool blocked = Physics.CheckSphere(sample, cellProbeRadius, obstacleLayers);

                    SentienceTileType tileType = hazard
                        ? SentienceTileType.Hazard
                        : blocked ? SentienceTileType.Wall : SentienceTileType.Empty;
                    if (!hazard && !blocked && hasGoal && x == goalX && y == goalY)
                        tileType = SentienceTileType.Goal;

                    cells[index++] = new SentienceCellInput
                    {
                        x = x,
                        y = y,
                        tile_type = (byte)tileType,
                        hazard_damage = hazard ? 5f : 0f
                    };
                }
            }

            bool reached = hasGoal &&
                Vector3.Distance(transform.position, goal.position) <= Mathf.Max(cellSize * 0.5f, 0.2f);
            _goalReached = reached;

            var world = new SentienceObservationInput
            {
                step = checked((int)Math.Min(_sequence, int.MaxValue)),
                pos_x = centerX,
                pos_y = centerY,
                energy = energy,
                max_energy = maxEnergy,
                goal_x = goalX,
                goal_y = goalY,
                has_goal = hasGoal ? (byte)1 : (byte)0,
                has_key = 0,
                goal_reached = reached ? (byte)1 : (byte)0,
                last_action_event = _lastEvent,
                last_damage = _lastDamage
            };

            frame = new SentienceObservationFrame
            {
                Sequence = ++_sequence,
                World = world,
                Cells = cells,
                HasCause = false
            };
            return true;
        }

        public SentienceAdapterFeedbackStatus Submit(SentienceActionRequest request)
        {
            if (request == null || _agent == null || !_agent.isOnNavMesh ||
                request.DecisionId.high == 0 || request.DecisionId.low == 0 ||
                _hasPending)
                return SentienceAdapterFeedbackStatus.Rejected;

            if (request.Action == (byte)SentienceActionType.Wait ||
                request.Action == (byte)SentienceActionType.Interact)
            {
                _lastEvent = (byte)SentienceEventType.None;
                energy = Mathf.Max(0f, energy - 0.1f);
                return SentienceAdapterFeedbackStatus.Completed;
            }

            int dx;
            int dy;
            switch ((SentienceActionType)request.Action)
            {
                case SentienceActionType.MoveN: dx = 0; dy = -1; break;
                case SentienceActionType.MoveS: dx = 0; dy = 1; break;
                case SentienceActionType.MoveE: dx = 1; dy = 0; break;
                case SentienceActionType.MoveW: dx = -1; dy = 0; break;
                default: return SentienceAdapterFeedbackStatus.Rejected;
            }

            int targetX = request.HasTarget ? request.TargetX : WorldToGrid(transform.position.x) + dx;
            int targetY = request.HasTarget ? request.TargetY : WorldToGrid(transform.position.z) + dy;
            Vector3 destination = GridToWorld(targetX, targetY);
            NavMeshHit hit;
            if (!NavMesh.SamplePosition(destination, out hit, cellSize * 0.75f, _agent.areaMask))
                return SentienceAdapterFeedbackStatus.Rejected;

            _agent.isStopped = false;
            if (!_agent.SetDestination(hit.position))
                return SentienceAdapterFeedbackStatus.Rejected;

            _pendingId = request.DecisionId;
            _hasPending = true;
            _pendingSince = Time.time;
            energy = Mathf.Max(0f, energy - 1f);
            _lastEvent = (byte)SentienceEventType.None;
            _lastDamage = 0f;
            return SentienceAdapterFeedbackStatus.Accepted;
        }

        public bool TryCancel(SentienceDecisionId decisionId)
        {
            if (!_hasPending || !_pendingId.Equals(decisionId)) return false;
            _agent.isStopped = true;
            _agent.ResetPath();
            FinishPending(SentienceAdapterFeedbackStatus.Interrupted, SentienceEventType.None);
            return true;
        }

        private void FinishPending(
            SentienceAdapterFeedbackStatus status,
            SentienceEventType eventType)
        {
            SentienceDecisionId completedId = _pendingId;
            _hasPending = false;
            _pendingId = default(SentienceDecisionId);
            _lastEvent = (byte)eventType;

            if (bridge != null)
                bridge.ReportExecutionFeedback(completedId, status);
        }

        private int WorldToGrid(float coordinate)
        {
            return Mathf.RoundToInt(coordinate / Mathf.Max(cellSize, 0.01f));
        }

        private Vector3 GridToWorld(int x, int y)
        {
            return new Vector3(x * cellSize, transform.position.y, y * cellSize);
        }

        private void OnDisable()
        {
            if (!_hasPending) return;
            _agent.isStopped = true;
            _agent.ResetPath();
            FinishPending(SentienceAdapterFeedbackStatus.Interrupted, SentienceEventType.None);
        }

        private void OnDrawGizmosSelected()
        {
            if (goal == null) return;
            Gizmos.color = Color.green;
            Gizmos.DrawWireSphere(goal.position, Mathf.Max(cellSize * 0.5f, 0.2f));
        }
    }
}

// Copyright (c) 2026. See repository LICENSE and package notices.
using UnityEngine;
using UnityEngine.AI;

/// <summary>Single-authority NavMesh movement lifecycle for a BURHAN NPC.</summary>
public sealed class MovementExecutor
{
    public enum State { Idle, Moving, Arrived, Blocked, TimedOut }

    private const float PositionEpsilon = 0.04f;
    private const float PathResolutionGraceSeconds = 1f;
    private const float ProgressTimeoutSeconds = 1.5f;
    private const float TotalTimeoutSeconds = 8f;
    private readonly NavMeshAgent _agent;
    private Vector2Int _targetGrid;
    private Vector3 _targetWorld;
    private Vector3 _lastPosition;
    private float _startedAt;
    private float _lastProgressAt;
    private float _lastRemaining = float.PositiveInfinity;

    public State CurrentState { get; private set; } = State.Idle;
    public string FailureReason { get; private set; } = string.Empty;
    public Vector2Int TargetGrid => _targetGrid;

    public MovementExecutor(NavMeshAgent agent)
    {
        _agent = agent;
        if (_agent != null)
        {
            // The NavMeshAgent is the sole physical-position authority.
            _agent.updatePosition = true;
            _agent.updateRotation = true;
        }
    }

    /// <summary>Starts one movement. A Moving command cannot be silently replaced.</summary>
    public bool Begin(Vector2Int targetGrid, Vector3 targetWorld)
    {
        if (CurrentState == State.Moving)
        {
            Debug.LogWarning("[BURHAN] MovementExecutor rejected a new target because another movement is still active. activeTarget=" + _targetGrid + "; requestedTarget=" + targetGrid);
            return false;
        }
        if (_agent == null || !_agent.enabled)
        {
            Fail(State.Blocked, "agent_unavailable");
            return false;
        }
        if (!_agent.isOnNavMesh)
        {
            Fail(State.Blocked, "agent_off_navmesh");
            return false;
        }

        const float sampleRadius = 0.35f;
        const float maxHorizontalProjection = 0.25f;
        const float maxVerticalProjection = 0.15f;
        bool sampled = NavMesh.SamplePosition(targetWorld, out var hit, sampleRadius, _agent.areaMask);
        float horizontalDelta = sampled
            ? Vector2.Distance(new Vector2(targetWorld.x, targetWorld.z), new Vector2(hit.position.x, hit.position.z))
            : float.PositiveInfinity;
        float verticalDelta = sampled ? Mathf.Abs(targetWorld.y - hit.position.y) : float.PositiveInfinity;
        if (!sampled || horizontalDelta > maxHorizontalProjection || verticalDelta > maxVerticalProjection)
        {
            bool probeFound = NavMesh.SamplePosition(targetWorld, out var probeHit, 2f, _agent.areaMask);
            int vertexCount = NavMesh.CalculateTriangulation().vertices.Length;
            Vector3 measuredHit = sampled ? hit.position : (probeFound ? probeHit.position : Vector3.positiveInfinity);
            Vector3 delta = sampled || probeFound ? measuredHit - targetWorld : Vector3.positiveInfinity;
            string diagnostic = "target_projection_rejected"
                + "; vertices=" + vertexCount
                + "; onNav=" + _agent.isOnNavMesh
                + "; agentPos=" + _agent.transform.position.ToString("F2")
                + "; dest=" + targetWorld.ToString("F2")
                + "; sampled=" + sampled
                + "; hit=" + measuredHit.ToString("F2")
                + "; dx=" + delta.x.ToString("F2")
                + "; dy=" + delta.y.ToString("F2")
                + "; dz=" + delta.z.ToString("F2")
                + "; probe2m=" + probeFound;
            Fail(State.Blocked, diagnostic);
            return false;
        }

        _agent.isStopped = false;
        _agent.ResetPath();
        bool destinationAccepted = _agent.SetDestination(hit.position);
        Debug.Log("[BURHAN] NavMeshAgent.SetDestination returned " + destinationAccepted
            + "; targetGrid=" + targetGrid + "; requestedWorld=" + targetWorld.ToString("F2")
            + "; sampledWorld=" + hit.position.ToString("F2") + "; agent=" + _agent.name);
        if (!destinationAccepted)
        {
            Fail(State.Blocked, "set_destination_failed");
            return false;
        }

        _targetGrid = targetGrid;
        _targetWorld = hit.position;
        _lastPosition = _agent.transform.position;
        _lastRemaining = float.PositiveInfinity;
        _startedAt = Time.time;
        _lastProgressAt = Time.time;
        FailureReason = string.Empty;
        CurrentState = State.Moving;
        return true;
    }

    /// <summary>Advances the active command; call regularly while movement is active.</summary>
    public State Tick()
    {
        if (CurrentState != State.Moving) return CurrentState;
        if (_agent == null || !_agent.enabled || !_agent.isOnNavMesh)
            return Fail(State.Blocked, "agent_off_navmesh");

        float elapsed = Time.time - _startedAt;
        if (elapsed > TotalTimeoutSeconds)
            return Fail(State.TimedOut, "movement_timeout");

        if (_agent.pathPending) return CurrentState;

        if (!_agent.hasPath)
        {
            // A cleared path does not imply that physical motion has stopped:
            // Unity may still be resolving agent velocity/avoidance. Never
            // classify a moving agent as blocked solely because hasPath is false.
            Vector3 terminalPosition = _agent.transform.position;
            float settleSpeed = GetSettleSpeed();

            // A transform displacement since the previous Tick is historical
            // evidence, not proof that the agent is still moving now. In
            // particular, a completed Warp/last movement step can leave a
            // settled agent displaced from the last sampled position. When
            // velocity is settled inside the target cell, accept arrival first.
            if (IsSettledInsideTargetCell(terminalPosition))
            {
                CurrentState = State.Arrived;
                FailureReason = string.Empty;
                return CurrentState;
            }

            bool positionChanged = Vector3.Distance(terminalPosition, _lastPosition) > PositionEpsilon;
            bool physicallyMoving = positionChanged ||
                _agent.velocity.sqrMagnitude > settleSpeed * settleSpeed;

            if (physicallyMoving)
            {
                if (positionChanged)
                {
                    _lastPosition = terminalPosition;
                    _lastProgressAt = Time.time;
                }

                // Allow residual physical motion to settle. A moving agent
                // crossing the target cell is not arrival; if it later stops
                // outside the target, the path-loss condition is reported.
                if (Time.time - _lastProgressAt > ProgressTimeoutSeconds)
                    return Fail(State.Blocked, "path_missing_no_physical_progress");

                return CurrentState;
            }

            return Fail(State.Blocked, "path_missing");
        }

        if (_agent.pathStatus == NavMeshPathStatus.PathInvalid)
            return Fail(State.Blocked, "path_invalid");

        if (_agent.pathStatus == NavMeshPathStatus.PathPartial)
            return Fail(State.Blocked, "path_partial");

        float remaining = _agent.remainingDistance;
        // Some Unity NavMeshAgent configurations report Infinity even while
        // following a complete, valid path. In that case derive the remaining
        // polyline length from the agent's current position and path corners.
        // This is a distance fallback only: path validity and physical arrival
        // checks remain authoritative below.
        if (float.IsNaN(remaining) || float.IsInfinity(remaining))
        {
            if (TryCalculateRemainingPathDistance(_agent, out float calculatedRemaining))
            {
                remaining = calculatedRemaining;
            }
            else
            {
                if (elapsed <= PathResolutionGraceSeconds)
                    return CurrentState;

                NavMeshPath diagnosticPath = _agent.path;
                int cornerCount = diagnosticPath == null ? -1 : diagnosticPath.corners.Length;
                string diagnostic = "remaining_distance_unavailable"
                    + "; elapsed=" + elapsed.ToString("F3")
                    + "; pathPending=" + _agent.pathPending
                    + "; hasPath=" + _agent.hasPath
                    + "; pathStatus=" + _agent.pathStatus
                    + "; remaining=" + remaining
                    + "; velocity=" + _agent.velocity.ToString("F3")
                    + "; desiredVelocity=" + _agent.desiredVelocity.ToString("F3")
                    + "; nextPosition=" + _agent.nextPosition.ToString("F3")
                    + "; transform=" + _agent.transform.position.ToString("F3")
                    + "; isStopped=" + _agent.isStopped
                    + "; isOnNavMesh=" + _agent.isOnNavMesh
                    + "; pathEndPosition=" + _agent.pathEndPosition.ToString("F3")
                    + "; pathCorners=" + cornerCount
                    + "; target=" + _targetWorld.ToString("F3");
                Debug.LogWarning("[BURHAN] MovementExecutor path diagnostic: " + diagnostic);
                return Fail(State.Blocked, diagnostic);
            }
        }

        Vector3 actualPosition = _agent.transform.position;
        bool moved = Vector3.Distance(actualPosition, _lastPosition) > PositionEpsilon;
        bool hasRemainingBaseline = !float.IsNaN(_lastRemaining) && !float.IsInfinity(_lastRemaining);
        bool distanceReduced = hasRemainingBaseline && remaining + PositionEpsilon < _lastRemaining;
        if (moved || distanceReduced)
        {
            _lastPosition = actualPosition;
            _lastRemaining = remaining;
            _lastProgressAt = Time.time;
        }
        else if (!hasRemainingBaseline)
        {
            // The first finite remaining-distance sample establishes a baseline;
            // it is not evidence that the agent made progress during this tick.
            _lastRemaining = remaining;
        }

        if (remaining <= _agent.stoppingDistance + 0.08f)
        {
            Vector2Int actualGrid = WorldToGrid(actualPosition);
            if (Vector2Int.Distance(actualGrid, _targetGrid) > 0.01f)
                return Fail(State.Blocked, "arrival_grid_mismatch");

            if (!IsSettledInsideTargetCell(actualPosition))
                return CurrentState;

            if (_targetGrid != WorldToGrid(_targetWorld) &&
                Vector3.Distance(actualPosition, _targetWorld) > 0.35f)
                return Fail(State.Blocked, "arrival_position_mismatch");

            _agent.ResetPath();
            CurrentState = State.Arrived;
            return CurrentState;
        }

        if (Time.time - _lastProgressAt > ProgressTimeoutSeconds)
        {
            // A NavMeshAgent can remain just inside the destination cell while
            // avoidance prevents it from converging on the cell center. Accept
            // only a settled agent whose actual transform maps to the requested
            // cell; a moving agent crossing the cell is not an arrival.
            if (IsSettledInsideTargetCell(actualPosition))
            {
                CurrentState = State.Arrived;
                FailureReason = string.Empty;
                return CurrentState;
            }
            return Fail(State.TimedOut, "no_physical_progress");
        }

        return CurrentState;
    }

    /// <summary>Explicitly cancels the current command; no implicit target replacement.</summary>
    public void Interrupt()
    {
        if (_agent != null && _agent.enabled && _agent.isOnNavMesh)
        {
            _agent.isStopped = true;
            _agent.ResetPath();
        }
        CurrentState = State.Idle;
        FailureReason = "interrupted";
    }

    private static bool TryCalculateRemainingPathDistance(NavMeshAgent agent, out float distance)
    {
        distance = float.PositiveInfinity;
        if (agent == null || !agent.enabled || !agent.isOnNavMesh ||
            agent.pathPending || !agent.hasPath ||
            agent.pathStatus != NavMeshPathStatus.PathComplete)
            return false;

        Vector3[] corners = agent.path.corners;
        if (corners == null || corners.Length < 2)
            return false;

        // steeringTarget identifies the active corner, avoiding counting path
        // segments that the agent has already traversed.
        Vector3 steeringTarget = agent.steeringTarget;
        int activeCorner = -1;
        float closestCornerDistance = float.PositiveInfinity;
        for (int i = 1; i < corners.Length; i++)
        {
            float candidate = (corners[i] - steeringTarget).sqrMagnitude;
            if (candidate < closestCornerDistance)
            {
                closestCornerDistance = candidate;
                activeCorner = i;
            }
        }

        if (activeCorner < 1 || float.IsInfinity(closestCornerDistance))
            return false;

        float total = Vector3.Distance(agent.nextPosition, corners[activeCorner]);
        for (int i = activeCorner + 1; i < corners.Length; i++)
            total += Vector3.Distance(corners[i - 1], corners[i]);

        if (float.IsNaN(total) || float.IsInfinity(total))
            return false;

        distance = total;
        return true;
    }

    public static Vector2Int WorldToGrid(Vector3 world)
    {
        return new Vector2Int(Mathf.RoundToInt(world.x), Mathf.RoundToInt(world.z));
    }

    private float GetSettleSpeed()
    {
        return Mathf.Max(0.2f, _agent.stoppingDistance + 0.05f);
    }

    private bool IsSettledInsideTargetCell(Vector3 position)
    {
        if (WorldToGrid(position) != _targetGrid)
            return false;

        float settleSpeed = GetSettleSpeed();
        return _agent.velocity.sqrMagnitude <= settleSpeed * settleSpeed;
    }

    private State Fail(State state, string reason)
    {
        // Capture the live NavMesh state before ResetPath mutates hasPath and
        // remainingDistance. Post-failure logs must describe the actual failure,
        // not the cleanup state.
        if (_agent != null && _agent.enabled)
        {
            string remaining = _agent.isOnNavMesh && _agent.hasPath
                ? _agent.remainingDistance.ToString("F3")
                : "unavailable";
            reason += "; preReset{"
                + "onNav=" + _agent.isOnNavMesh
                + "; pathPending=" + _agent.pathPending
                + "; hasPath=" + _agent.hasPath
                + "; pathStatus=" + _agent.pathStatus
                + "; remaining=" + remaining
                + "; velocity=" + _agent.velocity.ToString("F3")
                + "; desiredVelocity=" + _agent.desiredVelocity.ToString("F3")
                + "; nextPosition=" + _agent.nextPosition.ToString("F3")
                + "; transform=" + _agent.transform.position.ToString("F3")
                + "; target=" + _targetWorld.ToString("F3")
                + "; targetGrid=" + _targetGrid
                + "}";
            if (_agent.isOnNavMesh)
            {
                _agent.isStopped = true;
                _agent.ResetPath();
            }
        }
        CurrentState = state;
        FailureReason = reason;
        return CurrentState;
    }
}

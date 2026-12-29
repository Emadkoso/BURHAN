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
            return Fail(State.Blocked, "path_missing");

        if (_agent.pathStatus == NavMeshPathStatus.PathInvalid)
            return Fail(State.Blocked, "path_invalid");

        if (_agent.pathStatus == NavMeshPathStatus.PathPartial)
            return Fail(State.Blocked, "path_partial");

        float remaining = _agent.remainingDistance;
        // Unity can briefly report infinity immediately after SetDestination,
        // even after pathPending becomes false and hasPath becomes true. Treat
        // this as path-distance initialization, not as proof of a blocked path.
        // Keep the command active only for a bounded grace period; never report
        // arrival or reset the path until a finite distance is available.
        if (float.IsNaN(remaining) || float.IsInfinity(remaining))
        {
            if (elapsed <= PathResolutionGraceSeconds)
                return CurrentState;

            // Capture the complete Unity agent state before Fail() stops and
            // resets the path. This distinguishes a path-distance API issue
            // from a missing, invalid, stationary, or off-mesh agent.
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

        Vector3 actualPosition = _agent.transform.position;
        bool moved = Vector3.Distance(actualPosition, _lastPosition) > PositionEpsilon;
        bool distanceReduced = remaining + PositionEpsilon < _lastRemaining;
        if (moved || distanceReduced)
        {
            _lastPosition = actualPosition;
            _lastRemaining = remaining;
            _lastProgressAt = Time.time;
        }

        if (remaining <= _agent.stoppingDistance + 0.08f)
        {
            Vector2Int actualGrid = WorldToGrid(actualPosition);
            if (Vector2Int.Distance(actualGrid, _targetGrid) > 0.01f)
                return Fail(State.Blocked, "arrival_grid_mismatch");

            if (_targetGrid != WorldToGrid(_targetWorld) &&
                Vector3.Distance(actualPosition, _targetWorld) > 0.35f)
                return Fail(State.Blocked, "arrival_position_mismatch");

            _agent.ResetPath();
            CurrentState = State.Arrived;
            return CurrentState;
        }

        if (Time.time - _lastProgressAt > ProgressTimeoutSeconds)
            return Fail(State.TimedOut, "no_physical_progress");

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

    public static Vector2Int WorldToGrid(Vector3 world)
    {
        return new Vector2Int(Mathf.RoundToInt(world.x), Mathf.RoundToInt(world.z));
    }

    private State Fail(State state, string reason)
    {
        if (_agent != null && _agent.enabled && _agent.isOnNavMesh)
        {
            _agent.isStopped = true;
            _agent.ResetPath();
        }
        CurrentState = state;
        FailureReason = reason;
        return CurrentState;
    }
}

// Copyright (c) 2026. See repository LICENSE and package notices.
using UnityEngine;
using UnityEngine.AI;

/// <summary>Single-authority NavMesh movement lifecycle for a BURHAN NPC.</summary>
public sealed class MovementExecutor
{
    public enum State { Idle, Moving, Arrived, Blocked, TimedOut }

    private const float PositionEpsilon = 0.04f;
    private const float ProgressTimeoutSeconds = 1.5f;
    private const float TotalTimeoutSeconds = 8f;
    private readonly NavMeshAgent _agent;
    private readonly float _targetSampleRadius;
    private Vector2Int _targetGrid;
    private Vector3 _targetWorld;
    private Vector3 _lastPosition;
    private float _startedAt;
    private float _lastProgressAt;
    private float _lastRemaining = float.PositiveInfinity;

    public State CurrentState { get; private set; } = State.Idle;
    public string FailureReason { get; private set; } = string.Empty;
    public Vector2Int TargetGrid => _targetGrid;

    public MovementExecutor(NavMeshAgent agent, float targetSampleRadius = 0.45f)
    {
        _agent = agent;
        _targetSampleRadius = Mathf.Max(0.1f, targetSampleRadius);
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
            return false;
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

        if (!NavMesh.SamplePosition(targetWorld, out var hit, _targetSampleRadius, _agent.areaMask))
        {
            bool nearbyFound = NavMesh.SamplePosition(targetWorld, out var nearbyHit, 2f, _agent.areaMask);
            int vertexCount = NavMesh.CalculateTriangulation().vertices.Length;
            string nearby = nearbyFound
                ? "yes@" + nearbyHit.position.ToString("F2") + "/d=" + Vector3.Distance(targetWorld, nearbyHit.position).ToString("F2")
                : "no";
            string diagnostic = "target_sample_failed"
                + "; target=" + targetWorld.ToString("F2")
                + "; agentPos=" + _agent.transform.position.ToString("F2")
                + "; agentY=" + _agent.transform.position.y.ToString("F2")
                + "; enabled=" + _agent.enabled
                + "; onNav=" + _agent.isOnNavMesh
                + "; areaMask=" + _agent.areaMask
                + "; vertices=" + vertexCount
                + "; sampleRadius=" + _targetSampleRadius.ToString("F2")
                + "; probe2m=" + nearby;
            Fail(State.Blocked, diagnostic);
            return false;
        }

        _agent.isStopped = false;
        _agent.ResetPath();
        if (!_agent.SetDestination(hit.position))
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

    /// <summary>Advances the active command; call once per frame.</summary>
    public State Tick()
    {
        if (CurrentState != State.Moving) return CurrentState;
        if (_agent == null || !_agent.enabled || !_agent.isOnNavMesh)
            return Fail(State.Blocked, "agent_off_navmesh");

        if (Time.time - _startedAt > TotalTimeoutSeconds)
            return Fail(State.TimedOut, "movement_timeout");

        if (_agent.pathPending) return CurrentState;

        if (!_agent.hasPath)
            return Fail(State.Blocked, "path_missing");

        if (_agent.pathStatus == NavMeshPathStatus.PathInvalid)
            return Fail(State.Blocked, "path_invalid");

        if (_agent.pathStatus == NavMeshPathStatus.PathPartial)
            return Fail(State.Blocked, "path_partial");

        float remaining = _agent.remainingDistance;
        if (float.IsNaN(remaining) || float.IsInfinity(remaining))
            return Fail(State.Blocked, "remaining_distance_invalid");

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

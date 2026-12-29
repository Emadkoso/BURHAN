using System.Collections;
using System.Collections.Generic;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.AI;
using UnityEngine.TestTools;

public sealed class MovementExecutorPlayModeTests
{
    private NavMeshDataInstance _navMeshInstance;
    private GameObject _agentObject;

    [UnitySetUp]
    public IEnumerator SetUp()
    {
        // Keep both endpoints well inside the walkable surface. Testing close to
        // the generated NavMesh boundary can legitimately produce a partial path
        // after agent-radius erosion, even when SetDestination accepts the point.
        var source = new NavMeshBuildSource
        {
            shape = NavMeshBuildSourceShape.Box,
            size = new Vector3(20f, 0.2f, 20f),
            transform = Matrix4x4.TRS(new Vector3(10f, -0.1f, 10f), Quaternion.identity, Vector3.one),
            area = 0
        };
        var bounds = new Bounds(new Vector3(10f, 0f, 10f), new Vector3(22f, 4f, 22f));
        var settings = NavMesh.GetSettingsByID(0);
        var data = NavMeshBuilder.BuildNavMeshData(settings,
            new List<NavMeshBuildSource> { source }, bounds, Vector3.zero, Quaternion.identity);
        Assert.IsNotNull(data, "Test NavMesh must build.");
        _navMeshInstance = NavMesh.AddNavMeshData(data);
        yield return null;

        _agentObject = new GameObject("MovementExecutorTestAgent");
        var agent = _agentObject.AddComponent<NavMeshAgent>();
        agent.speed = 4f;
        agent.acceleration = 20f;
        agent.angularSpeed = 720f;
        agent.stoppingDistance = 0.05f;
        Assert.IsTrue(NavMesh.SamplePosition(new Vector3(2f, 0f, 2f), out var hit, 2f, NavMesh.AllAreas));
        Assert.IsTrue(agent.Warp(hit.position));
        yield return null;
    }

    private static IEnumerator WaitForAgentToSettle(NavMeshAgent agent)
    {
        agent.isStopped = true;
        float deadline = Time.realtimeSinceStartup + 1f;
        float settleSpeed = Mathf.Max(0.2f, agent.stoppingDistance + 0.05f);
        while (agent.velocity.sqrMagnitude > settleSpeed * settleSpeed &&
               Time.realtimeSinceStartup < deadline)
            yield return null;

        Assert.LessOrEqual(agent.velocity.sqrMagnitude, settleSpeed * settleSpeed,
            "The test fixture must wait for NavMeshAgent velocity to settle before simulating a cleared terminal path.");
    }

    [UnityTearDown]
    public IEnumerator TearDown()
    {
        if (_agentObject != null) Object.Destroy(_agentObject);
        if (_navMeshInstance.valid) NavMesh.RemoveNavMeshData(_navMeshInstance);
        yield return null;
    }

    [UnityTest]
    public IEnumerator ReachableTargetMovesPhysicallyAndSynchronizesGrid()
    {
        var agent = _agentObject.GetComponent<NavMeshAgent>();
        var executor = new MovementExecutor(agent);
        var start = agent.transform.position;
        var target = new Vector2Int(8, 2);
        var requestedWorld = new Vector3(8f, start.y, 2f);

        var calculatedPath = new NavMeshPath();
        Assert.IsTrue(NavMesh.CalculatePath(start, requestedWorld, agent.areaMask, calculatedPath),
            "Unity must calculate a path between the test endpoints.");
        Assert.AreEqual(NavMeshPathStatus.PathComplete, calculatedPath.status,
            "The fixture must provide a complete path before testing MovementExecutor.");

        Assert.IsTrue(executor.Begin(target, requestedWorld));
        Assert.AreEqual(MovementExecutor.State.Moving, executor.CurrentState);

        float deadline = Time.realtimeSinceStartup + 10f;
        while (executor.CurrentState == MovementExecutor.State.Moving &&
               Time.realtimeSinceStartup < deadline)
        {
            executor.Tick();
            yield return null;
        }

        Assert.AreEqual(MovementExecutor.State.Arrived, executor.CurrentState, executor.FailureReason);
        Assert.Greater(Vector3.Distance(start, agent.transform.position), 0.5f,
            "A completed command must produce real transform movement.");
        Assert.AreEqual(target, MovementExecutor.WorldToGrid(agent.transform.position),
            "Logical grid synchronization must derive from the actual transform.");
    }

    [UnityTest]
    public IEnumerator StalledAgentOutsideTargetCellTimesOutWithPreResetDiagnostics()
    {
        var agent = _agentObject.GetComponent<NavMeshAgent>();
        var executor = new MovementExecutor(agent);
        var target = new Vector2Int(8, 2);
        Assert.IsTrue(executor.Begin(target, new Vector3(8f, 0f, 2f)));
        agent.isStopped = true;
        executor.Tick(); // Establish the first finite remaining-distance baseline.

        yield return new WaitForSeconds(1.7f);

        Assert.AreEqual(MovementExecutor.State.TimedOut, executor.Tick());
        StringAssert.Contains("no_physical_progress", executor.FailureReason);
        StringAssert.Contains("preReset{", executor.FailureReason);
        StringAssert.Contains("hasPath=True", executor.FailureReason);
    }

    [UnityTest]
    public IEnumerator StalledAgentInsideTargetCellIsRecognizedAsArrived()
    {
        var agent = _agentObject.GetComponent<NavMeshAgent>();
        var target = new Vector2Int(13, 13);
        var destination = new Vector3(13f, 0f, 13f);
        var stalledInsideCell = new Vector3(12.749f, 0f, 13.023f);
        Assert.IsTrue(agent.Warp(stalledInsideCell),
            "The agent must be placed at the observed in-cell boundary position.");
        var executor = new MovementExecutor(agent);
        Assert.IsTrue(executor.Begin(target, destination));
        agent.isStopped = true;
        agent.ResetPath();

        Assert.AreEqual(target, MovementExecutor.WorldToGrid(agent.transform.position),
            "The observed physical position must map to the requested grid cell.");
        Assert.AreEqual(MovementExecutor.State.Arrived, executor.Tick(), executor.FailureReason);
        Assert.AreEqual(string.Empty, executor.FailureReason);
        yield return null;
    }

    [UnityTest]
    public IEnumerator ClearedPathAtPhysicalDestinationIsRecognizedAsArrived()
    {
        var agent = _agentObject.GetComponent<NavMeshAgent>();
        var executor = new MovementExecutor(agent);
        var target = new Vector2Int(8, 2);
        var destination = new Vector3(8f, agent.transform.position.y, 2f);

        Assert.IsTrue(executor.Begin(target, destination));
        Assert.IsTrue(agent.Warp(destination), "The agent must be moved to the accepted destination.");
        yield return WaitForAgentToSettle(agent);
        agent.ResetPath(); // Simulate Unity clearing the completed terminal path.

        Assert.AreEqual(MovementExecutor.State.Arrived, executor.Tick());
        Assert.AreEqual(string.Empty, executor.FailureReason);
        Assert.AreEqual(target, MovementExecutor.WorldToGrid(agent.transform.position));
        yield return null;
    }

    [UnityTest]
    public IEnumerator ClearedPathAtDestinationAllowsNavMeshBaseOffset()
    {
        var agent = _agentObject.GetComponent<NavMeshAgent>();
        agent.baseOffset = 1f;
        yield return null;

        Assert.IsTrue(NavMesh.SamplePosition(new Vector3(8f, 0f, 2f), out var groundHit, 1f, NavMesh.AllAreas));
        var target = new Vector2Int(8, 2);
        var destination = new Vector3(8f, groundHit.position.y, 2f);
        Assert.Greater(Mathf.Abs(agent.transform.position.y - groundHit.position.y), 0.5f,
            "The fixture must reproduce a character pivot above the NavMesh ground position.");
        var executor = new MovementExecutor(agent);
        Assert.IsTrue(executor.Begin(target, destination));
        Assert.IsTrue(agent.Warp(destination), "The agent must be placed at the accepted NavMesh destination.");
        yield return WaitForAgentToSettle(agent);
        agent.ResetPath();

        Assert.AreEqual(MovementExecutor.State.Arrived, executor.Tick(), executor.FailureReason);
        Assert.AreEqual(target, MovementExecutor.WorldToGrid(agent.transform.position));
    }

    [UnityTest]
    public IEnumerator MissingPathWithPhysicalMotionOutsideTargetIsNotImmediatelyBlocked()
    {
        var agent = _agentObject.GetComponent<NavMeshAgent>();
        var executor = new MovementExecutor(agent);
        var target = new Vector2Int(8, 2);
        Assert.IsTrue(executor.Begin(target, new Vector3(8f, 0f, 2f)));
        Assert.IsTrue(agent.Warp(new Vector3(4f, 0f, 4f)));
        agent.ResetPath();
        agent.velocity = new Vector3(0f, 0f, 1f);
        // NavMeshAgent applies externally assigned velocity on its next simulation update.
        yield return null;
        Assert.Greater(agent.velocity.sqrMagnitude, 0.2f * 0.2f,
            "The fixture must observe the commanded velocity after a NavMesh update.");

        Assert.AreEqual(MovementExecutor.State.Moving, executor.Tick(),
            "A moving agent without a path must be given time to settle, not immediately blocked.");
        yield return null;
    }

    [UnityTest]
    public IEnumerator MissingPathWithPhysicalMotionInsideTargetIsNotYetArrived()
    {
        var agent = _agentObject.GetComponent<NavMeshAgent>();
        var target = new Vector2Int(8, 2);
        var movingThroughCell = new Vector3(8.1f, 0f, 2f);
        var executor = new MovementExecutor(agent);
        Assert.IsTrue(executor.Begin(target, new Vector3(8f, 0f, 2f)));
        Assert.IsTrue(agent.Warp(movingThroughCell));
        agent.ResetPath();

        // Warp places the agent but does not represent traversal velocity.
        // Supply a controlled non-zero NavMeshAgent velocity so this fixture
        // actually exercises a moving agent inside the destination cell.
        agent.velocity = Vector3.forward * agent.speed;
        // velocity is a simulation output; a setter takes effect on the next update.
        yield return null;
        Assert.Greater(agent.velocity.sqrMagnitude, 0.2f * 0.2f,
            "The fixture must observe physical motion after a NavMesh update.");
        Assert.AreEqual(target, MovementExecutor.WorldToGrid(agent.transform.position));
        Assert.AreEqual(MovementExecutor.State.Moving, executor.Tick(),
            "Passing through the target cell at speed must not count as arrival.");

        // Release manual velocity control and let Unity publish the settled simulation state.
        agent.velocity = Vector3.zero;
        yield return null;
        Assert.LessOrEqual(agent.velocity.sqrMagnitude, 0.2f * 0.2f,
            "The fixture must observe the stopped NavMeshAgent after its next simulation update.");
        Assert.AreEqual(MovementExecutor.State.Arrived, executor.Tick(),
            "Once the agent settles inside the target cell, the command may complete.");
        yield return null;
    }

    [UnityTest]
    public IEnumerator StoppedAgentInsideTargetCellWithoutPathIsArrived()
    {
        var agent = _agentObject.GetComponent<NavMeshAgent>();
        var target = new Vector2Int(8, 2);
        Assert.IsTrue(agent.Warp(new Vector3(8.1f, 0f, 2f)));
        var executor = new MovementExecutor(agent);
        Assert.IsTrue(executor.Begin(target, new Vector3(8f, 0f, 2f)));
        agent.isStopped = true;
        agent.ResetPath();

        Assert.AreEqual(MovementExecutor.State.Arrived, executor.Tick());
        Assert.AreEqual(string.Empty, executor.FailureReason);
        yield return null;
    }

    [UnityTest]
    public IEnumerator LostPathWithStoppedAgentOutsideTargetIsBlocked()
    {
        var agent = _agentObject.GetComponent<NavMeshAgent>();
        var target = new Vector2Int(8, 2);
        Assert.IsTrue(agent.Warp(new Vector3(4f, 0f, 4f)));
        var executor = new MovementExecutor(agent);
        Assert.IsTrue(executor.Begin(target, new Vector3(8f, 0f, 2f)));
        agent.isStopped = true;
        agent.ResetPath();

        Assert.AreEqual(MovementExecutor.State.Blocked, executor.Tick());
        StringAssert.StartsWith("path_missing", executor.FailureReason);
        StringAssert.Contains("preReset{", executor.FailureReason);
        yield return null;
    }

    [UnityTest]
    public IEnumerator FastTraversalThroughTargetCellIsNotArrived()
    {
        var agent = _agentObject.GetComponent<NavMeshAgent>();
        var executor = new MovementExecutor(agent);
        var target = new Vector2Int(8, 2);
        Assert.IsTrue(executor.Begin(target, new Vector3(8f, 0f, 2f)));
        Assert.IsTrue(agent.Warp(new Vector3(8.1f, 0f, 2f)));
        agent.ResetPath();

        // Warp is instantaneous and resets movement state; explicitly establish
        // a non-zero velocity to model fast traversal through the target cell.
        agent.velocity = Vector3.forward * agent.speed;
        // velocity is a simulation output; a setter takes effect on the next update.
        yield return null;
        Assert.Greater(agent.velocity.sqrMagnitude, 0.2f * 0.2f,
            "The fixture must observe physical motion after a NavMesh update.");
        Assert.AreEqual(target, MovementExecutor.WorldToGrid(agent.transform.position));
        Assert.AreEqual(MovementExecutor.State.Moving, executor.Tick(),
            "A fast crossing of the destination cell must not be accepted as settled arrival.");
        yield return null;
    }

    [UnityTest]
    public IEnumerator OffNavMeshTargetFailsAndDoesNotChangeLogicalPosition()
    {
        var agent = _agentObject.GetComponent<NavMeshAgent>();
        var executor = new MovementExecutor(agent);
        var logicalPositionBefore = MovementExecutor.WorldToGrid(agent.transform.position);
        var originalTransform = agent.transform.position;

        Assert.IsFalse(executor.Begin(new Vector2Int(40, 40), new Vector3(40f, 0f, 40f)));
        Assert.AreEqual(MovementExecutor.State.Blocked, executor.CurrentState);
        StringAssert.StartsWith("target_projection_rejected", executor.FailureReason);
        Assert.Less(Vector3.Distance(originalTransform, agent.transform.position), 0.001f,
            "A rejected destination must not move the agent.");
        Assert.AreEqual(logicalPositionBefore, MovementExecutor.WorldToGrid(agent.transform.position),
            "The grid coordinate derived from the actual transform must remain unchanged after rejection.");
        yield return null;
    }

    [Test]
    public void MovingCommandCannotBeReplacedWithoutCompletionOrInterruption()
    {
        var agent = _agentObject.GetComponent<NavMeshAgent>();
        var executor = new MovementExecutor(agent);
        Assert.IsTrue(executor.Begin(new Vector2Int(8, 2), new Vector3(8f, 0f, 2f)));
        Assert.IsFalse(executor.Begin(new Vector2Int(2, 8), new Vector3(2f, 0f, 8f)));
        Assert.AreEqual(new Vector2Int(8, 2), executor.TargetGrid);
        executor.Interrupt();
        Assert.AreEqual(MovementExecutor.State.Idle, executor.CurrentState);
    }
}

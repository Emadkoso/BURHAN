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
        var source = new NavMeshBuildSource
        {
            shape = NavMeshBuildSourceShape.Box,
            size = new Vector3(12f, 0.2f, 12f),
            transform = Matrix4x4.TRS(new Vector3(6f, -0.1f, 6f), Quaternion.identity, Vector3.one),
            area = 0
        };
        var bounds = new Bounds(new Vector3(6f, 0f, 6f), new Vector3(14f, 4f, 14f));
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
        Assert.IsTrue(NavMesh.SamplePosition(new Vector3(1f, 0f, 1f), out var hit, 2f, NavMesh.AllAreas));
        Assert.IsTrue(agent.Warp(hit.position));
        yield return null;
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
        var target = new Vector2Int(5, 1);

        Assert.IsTrue(executor.Begin(target, new Vector3(5f, start.y, 1f)));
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
    public IEnumerator ElevatedAgentTargetProjectsOntoFlatNavMeshAndMoves()
    {
        var agent = _agentObject.GetComponent<NavMeshAgent>();
        var executor = new MovementExecutor(agent, targetSampleRadius: 1.25f);
        var start = agent.transform.position;
        var target = new Vector2Int(5, 1);
        var elevatedTarget = new Vector3(5f, start.y + 1f, 1f);

        Assert.IsTrue(executor.Begin(target, elevatedTarget), executor.FailureReason);
        float deadline = Time.realtimeSinceStartup + 10f;
        while (executor.CurrentState == MovementExecutor.State.Moving &&
               Time.realtimeSinceStartup < deadline)
        {
            executor.Tick();
            yield return null;
        }

        Assert.AreEqual(MovementExecutor.State.Arrived, executor.CurrentState, executor.FailureReason);
        Assert.Greater(Vector3.Distance(start, agent.transform.position), 0.5f);
        Assert.AreEqual(target, MovementExecutor.WorldToGrid(agent.transform.position));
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
        StringAssert.StartsWith("target_sample_failed", executor.FailureReason);
        Assert.Less(Vector3.Distance(originalTransform, agent.transform.position), 0.001f,
            "A rejected destination must not move the agent.");
        Assert.AreEqual(logicalPositionBefore, MovementExecutor.WorldToGrid(agent.transform.position),
            "The grid coordinate derived from the actual position must remain unchanged after rejection.");
        yield return null;
    }

    [Test]
    public void MovingCommandCannotBeReplacedWithoutCompletionOrInterruption()
    {
        var agent = _agentObject.GetComponent<NavMeshAgent>();
        var executor = new MovementExecutor(agent);
        Assert.IsTrue(executor.Begin(new Vector2Int(5, 1), new Vector3(5f, 0f, 1f)));
        Assert.IsFalse(executor.Begin(new Vector2Int(1, 5), new Vector3(1f, 0f, 5f)));
        Assert.AreEqual(new Vector2Int(5, 1), executor.TargetGrid);
        executor.Interrupt();
        Assert.AreEqual(MovementExecutor.State.Idle, executor.CurrentState);
    }
}

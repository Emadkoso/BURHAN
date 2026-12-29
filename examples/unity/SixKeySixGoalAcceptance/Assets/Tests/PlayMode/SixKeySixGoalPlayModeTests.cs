using System;
using System.Collections;
using System.Reflection;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;

/// <summary>
/// Full Unity runtime acceptance for six independently assigned NPC/key/goal tasks.
/// The demo lives in Assembly-CSharp, so the test uses reflection to keep the
/// TestAssemblies assembly boundary explicit.
/// </summary>
public sealed class SixKeySixGoalPlayModeTests
{
    private const string DemoTypeName = "BURHANSixKeySixGoalDemo, Assembly-CSharp";

    [UnityTest]
    public IEnumerator SixNpcsCollectDistinctKeysAndReachDistinctGoals()
    {
        Type demoType = ResolveDemoType();
        Component demo = FindOrCreateDemo(demoType);
        yield return null;

        Assert.AreEqual(32, ReadInt(demo, "MapWidth"), "The acceptance arena must be at least 32 cells wide.");
        Assert.AreEqual(32, ReadInt(demo, "MapHeight"), "The acceptance arena must be at least 32 cells high.");
        Assert.IsTrue(ReadBool(demo, "NavMeshBuilt"), "A runtime NavMesh must be built and registered.");
        Assert.IsTrue(ReadBool(demo, "AllRoutesComplete"),
            "All six start→key and key→goal NavMesh paths must be complete before the run.");
        Assert.AreEqual(6, ReadInt(demo, "ActiveNpcCount"));
        Assert.AreEqual(6, ReadInt(demo, "NpcsWithBrainsCount"));
        Assert.AreEqual(6, ReadInt(demo, "NpcsWithDistinctBrainsCount"),
            "Each NPC must own a different NPCBrain object.");
        Assert.AreEqual(6, ReadInt(demo, "NpcsOnNavMeshCount"));
        Assert.AreEqual(6, ReadInt(demo, "KeyMarkerCount"));
        Assert.AreEqual(6, ReadInt(demo, "GoalMarkerCount"));
        Assert.IsTrue(ReadBool(demo, "AllStartPositionsUnique"));
        Assert.IsTrue(ReadBool(demo, "AllKeyAssignmentsUnique"));
        Assert.IsTrue(ReadBool(demo, "AllGoalAssignmentsUnique"));

        float decisionDeadline = Time.realtimeSinceStartup + 15f;
        while (ReadInt(demo, "NpcsWithDecisionsCount") < 6 &&
               Time.realtimeSinceStartup < decisionDeadline)
            yield return null;
        Assert.AreEqual(6, ReadInt(demo, "NpcsWithDecisionsCount"),
            "Every NPC must execute its own NPCBrain decision loop.");

        float completionDeadline = Time.realtimeSinceStartup + 120f;
        while (ReadInt(demo, "GoalsReachedCount") < 6 &&
               Time.realtimeSinceStartup < completionDeadline)
            yield return null;

        Assert.AreEqual(6, ReadInt(demo, "KeysCollectedCount"),
            "Every NPC must collect exactly its assigned key; partial completion is failure.");
        Assert.AreEqual(6, ReadInt(demo, "GoalsReachedCount"),
            "All six NPCs must reach their own assigned goals; 5/6 is failure.");
        Assert.AreEqual(6, ReadInt(demo, "CompletedNpcCount"));
        Assert.AreEqual(6, ReadInt(demo, "NpcsThatMovedCount"),
            "Every NPC must physically move its Unity Transform, not merely change logical state.");

        MethodInfo reportMethod = demoType.GetMethod("GetNpcReport", BindingFlags.Instance | BindingFlags.Public);
        Assert.IsNotNull(reportMethod, "Missing per-NPC acceptance report.");
        for (int i = 0; i < 6; i++)
        {
            string report = (string)reportMethod.Invoke(demo, new object[] { i });
            StringAssert.Contains("keyCollected=True", report, "NPC " + i + " did not collect its assigned key: " + report);
            StringAssert.Contains("goalReached=True", report, "NPC " + i + " did not reach its assigned goal: " + report);
            StringAssert.Contains("moved=True", report, "NPC " + i + " did not physically move: " + report);
            StringAssert.Contains("failure=", report);
            UnityEngine.Debug.Log("[BURHAN][6x6][TEST-ACCEPTED] " + report);
        }
    }

    [Test]
    public void DuplicateKeyCoordinatesAreRejected()
    {
        Type demoType = ResolveDemoType();
        Vector2Int[] keys = GetAssignedCoordinates(demoType, "GetAssignedKey");
        Vector2Int[] goals = GetAssignedCoordinates(demoType, "GetAssignedGoal");
        keys[1] = keys[0];

        Assert.IsFalse(ValidateAssignmentTable(demoType, keys, goals, out string error),
            "The assignment validator must reject a key shared by two NPCs.");
        StringAssert.Contains("duplicate_key_coordinate", error);
    }

    [Test]
    public void DuplicateGoalCoordinatesAreRejected()
    {
        Type demoType = ResolveDemoType();
        Vector2Int[] keys = GetAssignedCoordinates(demoType, "GetAssignedKey");
        Vector2Int[] goals = GetAssignedCoordinates(demoType, "GetAssignedGoal");
        goals[1] = goals[0];

        Assert.IsFalse(ValidateAssignmentTable(demoType, keys, goals, out string error),
            "The assignment validator must reject a goal shared by two NPCs.");
        StringAssert.Contains("duplicate_goal_coordinate", error);
    }

    [Test]
    public void NpcCannotCollectAnotherNpcsKey()
    {
        Type demoType = ResolveDemoType();
        Vector2Int npcZeroKey = GetAssignedCoordinate(demoType, "GetAssignedKey", 0);
        Vector2Int npcOneKey = GetAssignedCoordinate(demoType, "GetAssignedKey", 1);
        Assert.IsTrue(IsAssigned(demoType, "IsKeyAssignedToNpc", 0, npcZeroKey));
        Assert.IsFalse(IsAssigned(demoType, "IsKeyAssignedToNpc", 0, npcOneKey),
            "NPC 0 must reject NPC 1's key.");
    }

    [Test]
    public void NpcCannotCompleteAnotherNpcsGoal()
    {
        Type demoType = ResolveDemoType();
        Vector2Int npcZeroGoal = GetAssignedCoordinate(demoType, "GetAssignedGoal", 0);
        Vector2Int npcOneGoal = GetAssignedCoordinate(demoType, "GetAssignedGoal", 1);
        Assert.IsTrue(IsAssigned(demoType, "IsGoalAssignedToNpc", 0, npcZeroGoal));
        Assert.IsFalse(IsAssigned(demoType, "IsGoalAssignedToNpc", 0, npcOneGoal),
            "NPC 0 must reject NPC 1's goal.");
    }

    private static Type ResolveDemoType()
    {
        Type type = Type.GetType(DemoTypeName);
        Assert.IsNotNull(type, "The six-key six-goal Unity runtime demo must compile.");
        return type;
    }

    private static Component FindOrCreateDemo(Type demoType)
    {
        foreach (MonoBehaviour component in UnityEngine.Object.FindObjectsOfType<MonoBehaviour>())
            if (component != null && component.GetType() == demoType)
                return component;

        var host = new GameObject("SixKeySixGoalPlayModeAcceptanceHost");
        return host.AddComponent(demoType);
    }

    private static int ReadInt(Component target, string name)
    {
        PropertyInfo property = target.GetType().GetProperty(name, BindingFlags.Instance | BindingFlags.Public);
        Assert.IsNotNull(property, "Missing read-only acceptance diagnostic: " + name);
        return (int)property.GetValue(target, null);
    }

    private static bool ReadBool(Component target, string name)
    {
        PropertyInfo property = target.GetType().GetProperty(name, BindingFlags.Instance | BindingFlags.Public);
        Assert.IsNotNull(property, "Missing read-only acceptance diagnostic: " + name);
        return (bool)property.GetValue(target, null);
    }

    private static Vector2Int[] GetAssignedCoordinates(Type type, string methodName)
    {
        var result = new Vector2Int[6];
        for (int i = 0; i < result.Length; i++)
            result[i] = GetAssignedCoordinate(type, methodName, i);
        return result;
    }

    private static Vector2Int GetAssignedCoordinate(Type type, string methodName, int index)
    {
        MethodInfo method = type.GetMethod(methodName, BindingFlags.Public | BindingFlags.Static);
        Assert.IsNotNull(method, "Missing assignment accessor: " + methodName);
        return (Vector2Int)method.Invoke(null, new object[] { index });
    }

    private static bool IsAssigned(Type type, string methodName, int npcIndex, Vector2Int coordinate)
    {
        MethodInfo method = type.GetMethod(methodName, BindingFlags.Public | BindingFlags.Static);
        Assert.IsNotNull(method, "Missing assignment guard: " + methodName);
        return (bool)method.Invoke(null, new object[] { npcIndex, coordinate });
    }

    private static bool ValidateAssignmentTable(Type type, Vector2Int[] keys, Vector2Int[] goals, out string error)
    {
        MethodInfo method = type.GetMethod("TryValidateAssignmentTable", BindingFlags.Public | BindingFlags.Static);
        Assert.IsNotNull(method, "Missing assignment-table validator.");
        object[] args = { keys, goals, null };
        bool valid = (bool)method.Invoke(null, args);
        error = (string)args[2];
        return valid;
    }
}

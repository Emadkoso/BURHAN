using System;
using System.Collections;
using System.Reflection;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;

/// <summary>
/// Exercises the actual six-NPC qualification demo in Unity Play Mode:
/// runtime world/NavMesh creation, independent managed brains, and decision ticks.
/// Reflection is intentional: the demo remains in Unity's default Assembly-CSharp
/// assembly while this test stays in its dedicated TestAssemblies assembly.
/// </summary>
public sealed class NpcBrainEndToEndPlayModeTests
{
    [UnityTest]
    public IEnumerator DemoBootsSixBrainsOnNavMeshAndProducesRealDecisions()
    {
        Type demoType = Type.GetType("SentienceNavMesh3DLatestDemo, Assembly-CSharp");
        Assert.IsNotNull(demoType, "The Unity project must compile the qualification demo.");

        Component demo = null;
        foreach (MonoBehaviour component in UnityEngine.Object.FindObjectsOfType<MonoBehaviour>())
        {
            if (component != null && component.GetType() == demoType)
            {
                demo = component;
                break;
            }
        }

        if (demo == null)
        {
            var host = new GameObject("NPCBrainEndToEndAcceptanceHost");
            demo = host.AddComponent(demoType);
        }

        Assert.AreEqual(6, ReadInt(demo, "ActiveNpcCount"),
            "All six configured NPCs must be spawned.");
        Assert.AreEqual(6, ReadInt(demo, "NpcsWithBrainsCount"),
            "Every spawned NPC must own a managed NPCBrain instance.");
        Assert.AreEqual(6, ReadInt(demo, "NpcsWithDistinctBrainsCount"),
            "All six NPCBrain references must be pairwise distinct by object identity.");
        Assert.AreEqual(6, ReadInt(demo, "NpcsOnNavMeshCount"),
            "Every spawned NPC must be registered on the runtime NavMesh.");

        float decisionDeadline = Time.realtimeSinceStartup + 8f;
        while (ReadInt(demo, "NpcsWithDecisionsCount") != 6 &&
               Time.realtimeSinceStartup < decisionDeadline)
            yield return null;

        Assert.AreEqual(6, ReadInt(demo, "NpcsWithDecisionsCount"),
            "Every NPC must complete at least one real NPCBrain.Step and produce a command.");

        int startingTick = ReadInt(demo, "CognitiveTickCount");
        float tickDeadline = Time.realtimeSinceStartup + 3f;
        while (ReadInt(demo, "CognitiveTickCount") < startingTick + 2 &&
               Time.realtimeSinceStartup < tickDeadline)
            yield return null;

        Assert.GreaterOrEqual(ReadInt(demo, "CognitiveTickCount"), startingTick + 2,
            "The cognitive loop must continue advancing after the first decisions.");

        // A decision count alone is insufficient: require the brain-to-executor-to-NavMesh
        // path to move at least one real Unity Transform from its post-spawn position.
        float movementDeadline = Time.realtimeSinceStartup + 15f;
        while (ReadInt(demo, "NpcsThatMovedCount") == 0 &&
               Time.realtimeSinceStartup < movementDeadline)
            yield return null;

        Assert.Greater(ReadInt(demo, "NpcsThatMovedCount"), 0,
            "At least one NPC must physically move in Unity as a consequence of NPCBrain decisions.");
    }

    private static int ReadInt(Component target, string propertyName)
    {
        PropertyInfo property = target.GetType().GetProperty(
            propertyName, BindingFlags.Instance | BindingFlags.Public);
        Assert.IsNotNull(property, "Missing read-only acceptance diagnostic: " + propertyName);
        return (int)property.GetValue(target, null);
    }
}

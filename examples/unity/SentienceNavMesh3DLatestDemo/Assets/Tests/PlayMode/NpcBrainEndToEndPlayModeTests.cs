using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;

/// <summary>
/// Exercises the actual six-NPC qualification demo in Unity Play Mode:
/// runtime world/NavMesh creation, independent managed brains, and decision ticks.
/// </summary>
public sealed class NpcBrainEndToEndPlayModeTests
{
    [UnityTest]
    public IEnumerator DemoBootsSixBrainsOnNavMeshAndProducesRealDecisions()
    {
        SentienceNavMesh3DLatestDemo demo = Object.FindObjectOfType<SentienceNavMesh3DLatestDemo>();
        if (demo == null)
        {
            var host = new GameObject("NPCBrainEndToEndAcceptanceHost");
            demo = host.AddComponent<SentienceNavMesh3DLatestDemo>();
        }

        Assert.IsNotNull(demo, "The qualification demo must be instantiated.");
        Assert.AreEqual(6, demo.ActiveNpcCount, "All six configured NPCs must be spawned.");
        Assert.AreEqual(6, demo.NpcsWithBrainsCount,
            "Every spawned NPC must own an independent managed NPCBrain instance.");
        Assert.AreEqual(6, demo.NpcsOnNavMeshCount,
            "Every spawned NPC must be registered on the runtime NavMesh.");

        float decisionDeadline = Time.realtimeSinceStartup + 8f;
        while (demo.NpcsWithDecisionsCount != 6 &&
               Time.realtimeSinceStartup < decisionDeadline)
            yield return null;

        Assert.AreEqual(6, demo.NpcsWithDecisionsCount,
            "Every NPC must complete at least one real NPCBrain.Step and produce a command.");

        int startingTick = demo.CognitiveTickCount;
        float tickDeadline = Time.realtimeSinceStartup + 3f;
        while (demo.CognitiveTickCount < startingTick + 2 &&
               Time.realtimeSinceStartup < tickDeadline)
            yield return null;

        Assert.GreaterOrEqual(demo.CognitiveTickCount, startingTick + 2,
            "The cognitive loop must continue advancing after the first decisions.");
    }
}

"""Regression tests for durable, per-agent TII memory isolation.

These tests use separate on-disk snapshots to model independent NPC/agent
processes. They verify that repeated restarts do not lose or cross-contaminate
identity-scoped knowledge.
"""

from sentience import TIIEngine


def test_many_agents_keep_memory_isolated_across_restarts(tmp_path):
    agent_count = 32
    snapshots = {}

    # First process lifetime: each agent writes a uniquely identifiable fact.
    for agent_id in range(agent_count):
        path = tmp_path / f"agent-{agent_id:03d}.json"
        engine = TIIEngine(seed=agent_id, persistence_path=str(path))
        engine.observe(
            "private_identity",
            {
                "agent_id": agent_id,
                "private_marker": f"marker-{agent_id:03d}",
            },
            source="isolation-regression",
            evidence_level="verified_fact",
            confidence=1.0,
        )
        engine.working_memory["restart_count"] = 0
        engine.save()
        snapshots[agent_id] = path

    # Simulate three independent process restarts and writes.
    for restart in range(1, 4):
        for agent_id, path in snapshots.items():
            restored = TIIEngine.load(str(path))
            identity = restored.knowledge_nodes["private_identity"].properties

            assert identity["agent_id"] == agent_id
            assert identity["private_marker"] == f"marker-{agent_id:03d}"
            assert restored.working_memory["restart_count"] == restart - 1

            restored.working_memory["restart_count"] = restart
            restored.observe(
                f"restart-{restart}",
                {"agent_id": agent_id, "restart": restart},
                source="isolation-regression",
                evidence_level="verified_fact",
                confidence=1.0,
            )
            restored.save()

    # Final verification: every snapshot contains only its owner's markers.
    for agent_id, path in snapshots.items():
        restored = TIIEngine.load(str(path))
        identity = restored.knowledge_nodes["private_identity"].properties

        assert identity["agent_id"] == agent_id
        assert identity["private_marker"] == f"marker-{agent_id:03d}"
        assert restored.working_memory["restart_count"] == 3

        for restart in range(1, 4):
            node = restored.knowledge_nodes[f"restart-{restart}"]
            assert node.properties == {"agent_id": agent_id, "restart": restart}

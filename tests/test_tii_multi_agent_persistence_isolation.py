"""Regression tests for per-agent TII snapshot persistence and isolation."""

from sentience import TIIEngine


def _assert_agent_snapshot(engine, agent_id, restart_count):
    expected_nodes = {"private_identity"} | {
        f"restart-{index}" for index in range(1, restart_count + 1)
    }
    assert set(engine.knowledge_nodes) == expected_nodes
    assert set(engine.semantic_memory) == expected_nodes
    assert engine.persistence_path is not None
    assert engine.working_memory == {
        "agent_id": agent_id,
        "restart_count": restart_count,
    }

    identity = engine.knowledge_nodes["private_identity"].properties
    assert identity == {
        "agent_id": agent_id,
        "private_marker": f"marker-{agent_id:03d}",
    }

    for index in range(1, restart_count + 1):
        node = engine.knowledge_nodes[f"restart-{index}"]
        assert node.properties == {"agent_id": agent_id, "restart": index}

    # Every persisted node must belong to this agent; foreign records fail closed.
    for node in engine.knowledge_nodes.values():
        assert node.properties["agent_id"] == agent_id


def test_many_agents_keep_memory_isolated_across_restarts(tmp_path):
    agent_count = 32
    paths = {
        agent_id: tmp_path / f"agent-{agent_id:03d}.json"
        for agent_id in range(agent_count)
    }
    assert len({path.resolve() for path in paths.values()}) == agent_count

    # First lifetime: each agent writes to its own durable snapshot.
    for agent_id, path in paths.items():
        engine = TIIEngine(ticks_per_game_day=86400, seed=agent_id, persistence_path=str(path))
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
        engine.working_memory.update(
            {"agent_id": agent_id, "restart_count": 0}
        )
        engine.save()

    # Keep all restored engines alive together. This catches accidental
    # process-global/shared mutable state leaking between independent agents.
    for restart in range(1, 4):
        restored_agents = {
            agent_id: TIIEngine.load(str(path))
            for agent_id, path in paths.items()
        }

        assert len(restored_agents) == agent_count
        for agent_id, restored in restored_agents.items():
            _assert_agent_snapshot(restored, agent_id, restart - 1)
            assert restored.persistence_path == paths[agent_id]

        # Mutate and persist each live engine only after all snapshots have
        # been loaded and checked for cross-agent contamination.
        for agent_id, restored in restored_agents.items():
            restored.working_memory["restart_count"] = restart
            restored.observe(
                f"restart-{restart}",
                {"agent_id": agent_id, "restart": restart},
                source="isolation-regression",
                evidence_level="verified_fact",
                confidence=1.0,
            )
            restored.save()

    # A final fresh load verifies the durable state, not just live objects.
    final_agents = {
        agent_id: TIIEngine.load(str(path))
        for agent_id, path in paths.items()
    }
    for agent_id, restored in final_agents.items():
        _assert_agent_snapshot(restored, agent_id, 3)

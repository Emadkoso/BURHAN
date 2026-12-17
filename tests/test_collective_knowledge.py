from sentience.collective import KnowledgeCommons, evidence_independence

def test_claim_identity_includes_scope_and_context():
    c = KnowledgeCommons()
    a = c.add_claim("a", "north passage dangerous", "hazard", "map-1", "day")
    b = c.add_claim("b", "north passage dangerous", "hazard", "map-2", "day")
    assert a["identity"] != b["identity"]

def test_revocation_reevaluates_descendants_and_preserves_independent_evidence():
    c = KnowledgeCommons()
    c.add_claim("a", "north blocked", "navigation")
    c.add_evidence("ea", "a", "agent-a", "sensor-a")
    c.add_claim("b", "take south", "navigation", derived_from=["a"])
    c.add_evidence("eb", "b", "agent-b", "agent-a", parent_evidence_ids=["ea"])
    c.add_claim("c", "inspect south room", "navigation", derived_from=["b"])
    c.add_evidence("ec", "c", "agent-c", "sensor-c")
    assert c.revoke_claim("a", "ea", "direct observation disproved it") == ["b", "c"]
    assert c.claims["a"]["status"] == "REVOKED"
    assert c.claims["b"]["status"] == "CONTESTED"
    assert c.claims["c"]["status"] == "SUPPORTED"
    assert "ec" in c.evidence

def test_copied_evidence_is_not_independent():
    c = KnowledgeCommons()
    c.add_claim("a", "goal north", "goal")
    c.add_evidence("root", "a", "agent-a", "sensor-a")
    c.add_claim("b", "goal north", "goal")
    c.add_evidence("copy", "b", "agent-b", "agent-a", parent_evidence_ids=["root"])
    assert evidence_independence(c, "root", "copy") == 0.0

def test_shared_frame_and_agent_correlation_discount():
    c = KnowledgeCommons()
    c.add_claim("a", "door open", "door")
    c.add_evidence("e1", "a", "agent-a", "sensor-a", observation_id="frame-7")
    c.add_claim("b", "door open", "door")
    c.add_evidence("e2", "b", "agent-b", "sensor-b", observation_id="frame-7")
    assert c.evidence_independence("e1", "e2") == 0.4
    assert c.evidence_independence("e1", "e2", 0.5) == 0.2

def test_replay_is_deterministic_and_hash_chained():
    c = KnowledgeCommons()
    c.add_claim("a", "bridge safe", "hazard")
    c.add_evidence("ea", "a", "agent-a", "sensor-a")
    c.add_claim("b", "use bridge", "navigation", derived_from=["a"])
    c.add_evidence("eb", "b", "agent-b", "agent-a", parent_evidence_ids=["ea"])
    c.revoke_claim("a", "ea", "bridge collapsed")
    restored = KnowledgeCommons.from_json(c.to_json())
    assert restored.to_json() == c.to_json()
    assert restored.verify_event_chain()
    assert restored.claims["b"]["status"] == "CONTESTED"

def test_tampered_event_log_is_rejected():
    c = KnowledgeCommons()
    c.add_claim("a", "claim", "domain")
    tampered = c.to_json().replace('"claim"', '"altered"', 1)
    try:
        KnowledgeCommons.from_json(tampered)
    except ValueError as exc:
        assert "integrity" in str(exc)
    else:
        raise AssertionError("tampered event log accepted")

def test_invalid_dependency_and_correlation_are_rejected():
    c = KnowledgeCommons()
    try:
        c.add_claim("a", "claim", "domain", derived_from=["missing"])
    except ValueError:
        pass
    else:
        raise AssertionError("unknown dependency accepted")
    c.add_claim("a", "claim", "domain")
    c.add_evidence("e", "a", "agent", "source")
    try:
        c.evidence_independence("e", "e", 1.5)
    except ValueError:
        pass
    else:
        raise AssertionError("invalid correlation accepted")

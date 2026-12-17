from sentience.collective import KnowledgeCommons, evidence_independence
from sentience.brain import NPCBrain
from sentience.types import BudgetConfig, CellPerception, SignClaim, WorldObservation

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
    assert c.evidence_independence("e1", "e2") == 0.0
    assert c.evidence_independence("e1", "e2", 0.5) == 0.0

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


def _calibration_pair(c, index, category, expected):
    """Build one deterministic pair for the documented calibration rubric."""
    a_claim, b_claim = "cal-a-%d" % index, "cal-b-%d" % index
    c.add_claim(a_claim, "calibration claim", "calibration")
    c.add_claim(b_claim, "calibration claim", "calibration")
    if category == "same_agent_same_frame":
        a = dict(reporter_id="agent-x", source_id="sensor-x", observation_id="frame-%d" % index)
        b = dict(reporter_id="agent-x", source_id="sensor-x", observation_id="frame-%d" % index)
    elif category == "same_agent_different_frames":
        a = dict(reporter_id="agent-x", source_id="sensor-x", observation_id="frame-a-%d" % index)
        b = dict(reporter_id="agent-x", source_id="sensor-x", observation_id="frame-b-%d" % index)
    elif category == "different_agents_same_source":
        a = dict(reporter_id="agent-a", source_id="shared-sensor", observation_id="frame-a-%d" % index)
        b = dict(reporter_id="agent-b", source_id="shared-sensor", observation_id="frame-b-%d" % index)
    elif category == "different_agents_different_sources":
        a = dict(reporter_id="agent-a", source_id="sensor-a", observation_id=None)
        b = dict(reporter_id="agent-b", source_id="sensor-b", observation_id=None)
    else:
        a = dict(reporter_id="agent-a", source_id="sensor-a", observation_id="vision-a-%d" % index)
        b = dict(reporter_id="agent-b", source_id="sensor-b", observation_id="vision-b-%d" % index)
    c.add_evidence("cal-ea-%d" % index, a_claim, a["reporter_id"], a["source_id"], observation_id=a["observation_id"])
    c.add_evidence("cal-eb-%d" % index, b_claim, b["reporter_id"], b["source_id"], observation_id=b["observation_id"])
    return c.evidence_independence("cal-ea-%d" % index, "cal-eb-%d" % index), expected


def test_independence_calibration_100_pairs():
    c = KnowledgeCommons()
    cases = [
        ("same_agent_same_frame", 0.0),
        ("same_agent_different_frames", 0.3),
        ("different_agents_same_source", 0.4),
        ("different_agents_different_sources", 0.7),
        ("different_agents_different_sources_different_vision", 1.0),
    ]
    results = []
    for category, expected in cases:
        for i in range(20):
            actual, target = _calibration_pair(c, len(results), category, expected)
            results.append((category, actual, target))
    assert len(results) == 100
    for category, actual, expected in results:
        assert abs(actual - expected) <= 0.15, (category, actual, expected)
    assert {category for category, _, _ in results} == {x[0] for x in cases}


def test_cascade_revocation_four_levels_and_independent_terminal_evidence():
    c = KnowledgeCommons()
    for cid, content, parents in [
        ("a", "A root fact", []), ("b", "B derived", ["a"]),
        ("c", "C derived", ["b"]), ("d", "D derived", ["c"]),
        ("d-independent", "D independently verified", ["c"]),
    ]:
        c.add_claim(cid, content, "cascade", derived_from=parents)
    c.add_evidence("ea", "a", "agent-a", "sensor-a")
    c.add_evidence("eb", "b", "agent-b", "agent-a", parent_evidence_ids=["ea"])
    c.add_evidence("ec", "c", "agent-c", "agent-b", parent_evidence_ids=["eb"])
    c.add_evidence("ed", "d", "agent-d", "agent-c", parent_evidence_ids=["ec"])
    c.add_evidence("ed-independent", "d-independent", "agent-e", "sensor-e")
    c.revoke_claim("a", "ea", "root evidence disproved")
    assert [c.claims[x]["status"] for x in ("a", "b", "c", "d")] == [
        "REVOKED", "CONTESTED", "CONTESTED", "CONTESTED"]
    assert c.claims["d-independent"]["status"] == "SUPPORTED"


def test_reinstatement_restores_claim_and_rechecks_descendants():
    c = KnowledgeCommons()
    c.add_claim("a", "bridge is safe", "navigation")
    c.add_evidence("a-bad", "a", "agent-a", "sensor-a", outcome="contradicts")
    c.add_claim("b", "cross bridge", "navigation", derived_from=["a"])
    c.add_evidence("b-e", "b", "agent-b", "agent-a", parent_evidence_ids=["a-bad"])
    c.add_claim("c", "reach east bank", "navigation", derived_from=["b"])
    c.add_evidence("c-e", "c", "agent-c", "agent-b", parent_evidence_ids=["b-e"])
    c.revoke_claim("a", "a-bad", "initial sensor report")
    assert c.claims["b"]["status"] == "CONTESTED"
    assert c.claims["c"]["status"] == "CONTESTED"
    c.add_evidence("a-good", "a", "agent-independent", "sensor-independent", outcome="supports")
    affected = c.reinstate_claim("a", "a-good", "independent verification corrected the record")
    assert affected == ["b", "c"]
    assert [c.claims[x]["status"] for x in ("a", "b", "c")] == [
        "SUPPORTED", "SUPPORTED", "SUPPORTED"]
    restored = KnowledgeCommons.from_json(c.to_json())
    assert restored.claims["a"]["status"] == "SUPPORTED"
    assert restored.claims["b"]["status"] == "SUPPORTED"
    assert restored.claims["c"]["status"] == "SUPPORTED"
    assert restored.claims["a"]["revoked_by"] == "a-bad"


def test_query_trust_returns_auditable_source_domain_summary():
    c = KnowledgeCommons()
    c.add_claim("q1", "north route safe", "goal", scope="map-a")
    c.add_evidence("q1-e1", "q1", "agent-1", "sign-7", observation_id="frame-1")
    c.add_claim("q2", "east route safe", "goal", scope="map-a")
    c.add_evidence("q2-e1", "q2", "agent-2", "sign-7", observation_id="frame-2", outcome="contradicts")
    result = c.query_trust("sign-7", "goal")
    assert result["sample_size"] == 2
    assert result["supports"] == 1
    assert result["contradictions"] == 1
    assert result["trust_score"] == 0.5
    assert result["support_rate"] == 0.5
    assert [item["evidence_id"] for item in result["isnad_chain"]] == ["q1-e1", "q2-e1"]
    assert result["score_semantics"].startswith("Beta(1,1)")
    unknown = c.query_trust("unseen", "goal")
    assert unknown["trust_score"] is None
    assert unknown["sample_size"] == 0


def test_npc_brain_uses_commons_for_cold_start_claim_selection():
    commons = KnowledgeCommons()
    for index in range(10):
        for source, outcome in (("trusted-source", "supports"), ("untrusted-source", "contradicts")):
            claim_id = f"history-{source}-{index}"
            commons.add_claim(claim_id, "historical goal sign", "goal")
            commons.add_evidence(
                f"evidence-{source}-{index}", claim_id, f"reporter-{index}",
                source, observation_id=f"frame-{source}-{index}", outcome=outcome,
            )

    brain = NPCBrain(ticks_per_game_day=86400, knowledge_commons=commons)
    brain.homeostasis.state.uncertainty = 0.0
    tracker = brain.beliefs.evidence
    tracker.register_claim(SignClaim("goal", 8, 0), "untrusted-source", 0)
    tracker.register_claim(SignClaim("goal", 0, 8), "trusted-source", 0)
    obs = WorldObservation(step=0, position=(0, 0), energy=100.0, max_energy=100.0)
    subgoal, target = brain._select_subgoal(obs)
    assert subgoal == "provisional_claim_goal"
    assert target == (0, 8)

    control = NPCBrain(ticks_per_game_day=86400)
    control.homeostasis.state.uncertainty = 0.0
    control.beliefs.evidence.register_claim(SignClaim("goal", 0, 8), "trusted-source", 0)
    control_subgoal, control_target = control._select_subgoal(obs)
    assert control_subgoal == "frontier"
    assert control_target is None


def test_query_trust_uses_recent_evidence_to_detect_source_drift():
    c = KnowledgeCommons()
    for index in range(20):
        claim_id = f"drift-old-{index}"
        c.add_claim(claim_id, "historical claim", "goal")
        c.add_evidence(f"drift-old-e-{index}", claim_id, "reporter", "drifting",
                       observation_id=f"old-{index}", outcome="supports")
    for index in range(20):
        claim_id = f"drift-new-{index}"
        c.add_claim(claim_id, "recent claim", "goal")
        c.add_evidence(f"drift-new-e-{index}", claim_id, "reporter", "drifting",
                       observation_id=f"new-{index}", outcome="contradicts")
    result = c.query_trust("drifting", "goal")
    assert result["sample_size"] == 40
    assert result["recent_sample_size"] == 20
    assert result["support_rate"] == 0.0
    assert result["trust_score"] < 0.1


def test_direct_local_contradiction_overrides_shared_historical_trust():
    commons = KnowledgeCommons()
    for index in range(10):
        claim_id = f"prior-{index}"
        commons.add_claim(claim_id, "historical goal sign", "goal")
        commons.add_evidence(f"prior-e-{index}", claim_id, f"reporter-{index}",
                             "historically-good", observation_id=f"prior-frame-{index}")
    brain = NPCBrain(ticks_per_game_day=86400, knowledge_commons=commons)
    brain.homeostasis.state.uncertainty = 0.0
    brain.beliefs.evidence.register_claim(
        SignClaim("goal", 8, 0), "historically-good", 0
    )
    obs = WorldObservation(step=0, position=(0, 0), energy=100.0, max_energy=100.0)
    assert brain._select_subgoal(obs) == ("provisional_claim_goal", (8, 0))

    brain.beliefs.update_from_observation(
        1, [CellPerception(x=8, y=0, tile_type="empty")]
    )
    feedback_obs = WorldObservation(
        step=1, position=(0, 0), energy=100.0, max_energy=100.0,
        scenario_name="direct-feedback-test",
    )
    brain._publish_commons_evidence(feedback_obs)
    assert len(commons.evidence) == 11
    subgoal, target = brain._select_subgoal(feedback_obs)
    assert subgoal == "frontier"
    assert target is None



def test_tabayyun_gate_rejects_source_reputation_without_claim_evidence():
    from sentience.tabayyun import TabayyunGate

    # A historically reliable source is intentionally not an input to this gate.
    assert not TabayyunGate.allows_irreversible_action(
        directly_verified=False,
        independent_claim_support=False,
    )


def test_tabayyun_gate_allows_reversible_exploration_without_verification():
    from sentience.tabayyun import TabayyunGate

    assert TabayyunGate.allows_irreversible_action(
        irreversible=False,
        directly_verified=False,
        independent_claim_support=False,
    )


def test_tabayyun_gate_allows_direct_verification_or_independent_claim_support():
    from sentience.tabayyun import TabayyunGate

    assert TabayyunGate.allows_irreversible_action(directly_verified=True)
    assert TabayyunGate.allows_irreversible_action(
        directly_verified=False,
        independent_claim_support=True,
    )


def test_npc_brain_blocks_interaction_at_an_unverified_provisional_claim():
    from sentience.types import ActionType

    brain = NPCBrain(ticks_per_game_day=86400)
    brain._select_subgoal = lambda obs: ("provisional_claim_goal", obs.position)
    command = brain.step(WorldObservation(
        step=0, position=(0, 0), energy=100.0, max_energy=100.0,
        visible_cells=[],
    ))
    assert command.action == ActionType.WAIT
    assert command.intent_reason == "tabayyun_defer_unverified_claim"
    assert command.subgoal == "tabayyun_defer"


def test_adversarial_tabayyun_blocks_high_reputation_false_claim_then_recovers():
    """A ~0.68-reputation source points at a false target; direct evidence wins."""
    from sentience.types import ActionType

    commons = KnowledgeCommons()
    # Beta(1,1)-smoothed recent score: (14 + 1) / (20 + 2) = 0.6818.
    for index in range(20):
        claim_id = f"adversarial-history-{index}"
        commons.add_claim(claim_id, "historical goal report", "goal")
        commons.add_evidence(
            f"adversarial-evidence-{index}", claim_id,
            reporter_id=f"historical-agent-{index}",
            source_id="high-reputation-source",
            observation_id=f"historical-frame-{index}",
            outcome="supports" if index < 14 else "contradicts",
        )
    assert abs(commons.query_trust("high-reputation-source", "goal")["trust_score"] - 0.6818) < 0.001

    brain = NPCBrain(
        ticks_per_game_day=86400, knowledge_commons=commons, seed=7,
        budget=BudgetConfig(local_uncertainty_radius=1),
    )
    brain.homeostasis.state.uncertainty = 0.0
    # False report: goal is alleged to be at the agent's current position (0, 0).
    brain.beliefs.evidence.register_claim(
        SignClaim("goal", 0, 0), "high-reputation-source", 0
    )
    initial = WorldObservation(
        step=0, position=(0, 0), energy=100.0, max_energy=100.0,
        visible_cells=[
            CellPerception(x=x, y=y, tile_type="empty")
            for x, y in (
                (-1, -1), (0, -1), (1, -1), (-1, 0),
                (1, 0), (-1, 1), (0, 1), (1, 1),
            )
        ],
        scenario_name="adversarial_tabayyun_high_reputation_false_claim",
    )
    assert brain._select_subgoal(initial) == ("provisional_claim_goal", (0, 0))

    # The agent reaches the alleged target and requests the irreversible interaction.
    blocked = brain.step(initial)
    assert blocked.action == ActionType.WAIT
    assert blocked.intent_reason == "tabayyun_defer_unverified_claim"
    assert blocked.algorithm == "TABAYYUN_GATE"
    assert blocked.subgoal == "tabayyun_defer"

    # Direct observation disproves (0, 0) and reveals the real goal at (1, 0).
    verified_path = WorldObservation(
        step=1, position=(0, 0), energy=100.0, max_energy=100.0,
        visible_cells=[
            CellPerception(x=0, y=0, tile_type="empty"),
            CellPerception(x=1, y=0, tile_type="goal"),
        ],
        last_action_event="none",
        scenario_name="adversarial_tabayyun_high_reputation_false_claim",
    )
    move = brain.step(verified_path)
    assert move.action == ActionType.MOVE_E

    at_true_goal = WorldObservation(
        step=2, position=(1, 0), energy=100.0, max_energy=100.0,
        visible_cells=[CellPerception(x=1, y=0, tile_type="goal")],
        last_action_event="moved",
        scenario_name="adversarial_tabayyun_high_reputation_false_claim",
    )
    final = brain.step(at_true_goal)
    assert final.action == ActionType.INTERACT
    assert final.target == (1, 0)
    assert final.subgoal == "goal"

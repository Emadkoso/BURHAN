import pytest

from burhan.multi_agent_governance import GovernanceError, MultiAgentGovernance


def test_initial_roster_has_ten_distinct_governed_roles():
    control = MultiAgentGovernance()
    roster = control.roster()
    assert roster["agent_count"] == 10
    assert len(roster["role_counts"]) == 10
    assert len({agent["agent_id"] for agent in roster["agents"]}) == 10


def test_roster_scales_to_one_hundred_without_replacing_identities():
    control = MultiAgentGovernance()
    original = set(control.agents)
    roster = control.scale_roster(100)
    assert roster["agent_count"] == 100
    assert original.issubset(set(control.agents))
    assert set(roster["role_counts"].values()) == {10}


def test_roster_cannot_exceed_one_hundred_or_shrink():
    control = MultiAgentGovernance()
    with pytest.raises(GovernanceError):
        control.scale_roster(101)
    with pytest.raises(GovernanceError):
        control.scale_roster(9)


def test_capability_routing_assigns_eligible_agent_only():
    control = MultiAgentGovernance()
    control.create_task("security-1", "Threat review", ["security_review"])
    task = control.assign_task("security-1")
    assert control.agents[task["assigned_agent"]]["role"] == "security_reviewer"


def test_agents_cannot_self_assign_work_outside_their_capabilities():
    control = MultiAgentGovernance()
    control.create_task("docs-1", "Write guide", ["documentation"])
    with pytest.raises(GovernanceError):
        control.assign_task("docs-1", agent_id="core_engineer-001")


def test_result_requires_evidence_and_independent_review():
    control = MultiAgentGovernance()
    control.create_task("impl-1", "Implement feature", ["implementation"])
    task = control.assign_task("impl-1")
    author = task["assigned_agent"]
    with pytest.raises(GovernanceError):
        control.submit_result("impl-1", author, "Done", [])
    control.submit_result("impl-1", author, "Implemented", ["commit:abc123"], ["src/new.py"], "passed")
    with pytest.raises(GovernanceError):
        control.review_result("impl-1", author, "accept", ["looks good"])
    reviewer = "independent_reviewer-001"
    accepted = control.review_result("impl-1", reviewer, "accept", ["diff reviewed", "tests passed"])
    assert accepted["status"] == "accepted"
    assert accepted["assigned_agent"] != accepted["reviewer"]


def test_failed_tests_cannot_be_accepted():
    control = MultiAgentGovernance()
    control.create_task("test-fail", "Failing change", ["implementation"])
    task = control.assign_task("test-fail")
    control.submit_result(
        "test-fail", task["assigned_agent"], "Implemented",
        ["commit:deadbeef"], ["src/failing.py"], "failed",
    )
    with pytest.raises(GovernanceError):
        control.review_result(
            "test-fail", "independent_reviewer-001", "accept", ["approve anyway"],
        )


def test_merge_requires_independent_acceptance_and_host_approval():
    control = MultiAgentGovernance(
        host_authorizer=lambda actor, action: actor == "repository-owner"
    )
    control.create_task("release-1", "Release change", ["implementation"])
    task = control.assign_task("release-1")
    control.submit_result(
        "release-1", task["assigned_agent"], "Ready",
        ["commit:cafe123"], ["src/release.py"], "passed",
    )
    control.review_result(
        "release-1", "independent_reviewer-001", "accept", ["reviewed"],
    )
    with pytest.raises(GovernanceError):
        control.authorize_merge("release-1", "agent-1", False)
    authorized = control.authorize_merge("release-1", "repository-owner", True)
    assert authorized["status"] == "merge_authorized"
    merged = control.record_merge("release-1", "repository-owner", True)
    assert merged["status"] == "merged"


def test_overlapping_active_changes_are_flagged_as_conflict():
    control = MultiAgentGovernance(
        agent_count=20,
        host_authorizer=lambda actor, action: actor == "repository-owner",
    )
    control.create_task("task-a", "Change A", ["implementation"])
    control.create_task("task-b", "Change B", ["implementation"])
    a = control.assign_task("task-a")
    b = control.assign_task("task-b")
    control.submit_result("task-a", a["assigned_agent"], "A", ["commit:a"], ["shared.py"])
    result = control.submit_result("task-b", b["assigned_agent"], "B", ["commit:b"], ["shared.py"])
    assert result["status"] == "conflict"
    assert control.tasks["task-a"]["status"] == "conflict"
    with pytest.raises(GovernanceError):
        control.review_result("task-b", "independent_reviewer-001", "accept", ["ok"])


def test_audit_hash_chain_is_valid_and_reports_non_persistence():
    control = MultiAgentGovernance()
    control.create_task("audit-1", "Audit", ["documentation"])
    audit = control.audit()
    assert audit["integrity_valid"] is True
    assert audit["event_count"] == 2
    assert audit["persistent"] is False
    assert audit["independent_checkpoint"] is False


def test_conflict_requires_host_authorized_resolution_not_agent_vote():
    control = MultiAgentGovernance(
        agent_count=20,
        host_authorizer=lambda actor, action: actor == "repository-owner",
    )
    control.create_task("left", "Left change", ["implementation"])
    control.create_task("right", "Right change", ["implementation"])
    left = control.assign_task("left")
    right = control.assign_task("right")
    control.submit_result("left", left["assigned_agent"], "Left", ["commit:left"], ["same.py"])
    control.submit_result("right", right["assigned_agent"], "Right", ["commit:right"], ["same.py"])
    with pytest.raises(GovernanceError):
        control.resolve_conflict("left", "right", "untrusted-agent", "left")
    resolved = control.resolve_conflict("left", "right", "repository-owner", "left")
    assert resolved["kept_task"]["status"] == "review_required"
    assert resolved["changes_requested_task"]["status"] == "changes_requested"
    requeued = control.requeue_task("right", "repository-owner")
    assert requeued["status"] == "queued"
    assert requeued["assigned_agent"] is None


def test_public_roster_and_task_views_are_defensive_copies():
    control = MultiAgentGovernance()
    roster = control.agents
    roster["core_engineer-001"]["capabilities"].append("merge_anything")
    assert "merge_anything" not in control.agents["core_engineer-001"]["capabilities"]
    control.create_task("immutable-view", "Read-only view", ["documentation"])
    view = control.tasks
    view["immutable-view"]["status"] = "merged"
    assert control.tasks["immutable-view"]["status"] == "queued"


def test_string_instead_of_sequence_is_rejected_for_capabilities():
    control = MultiAgentGovernance()
    with pytest.raises(GovernanceError):
        control.create_task("bad-input", "Bad input", "implementation")


@pytest.mark.parametrize("test_status", ["not_run", "blocked"])
def test_code_changes_with_unverified_test_status_cannot_be_accepted(test_status):
    control = MultiAgentGovernance()
    task_id = "code-" + test_status
    control.create_task(task_id, "Code change", ["implementation"])
    task = control.assign_task(task_id)
    control.submit_result(
        task_id, task["assigned_agent"], "Changed code",
        ["commit:" + test_status], ["src/change.py"], test_status,
    )
    with pytest.raises(GovernanceError):
        control.review_result(
            task_id, "independent_reviewer-001", "accept", ["approve"],
        )



def test_high_risk_requires_independent_and_evidence_reviews():
    control = MultiAgentGovernance()
    control.create_task("high-risk", "High risk change", ["implementation"], risk="high")
    task = control.assign_task("high-risk")
    control.submit_result(
        "high-risk", task["assigned_agent"], "Changed code",
        ["commit:high"], ["src/high.py"], "passed",
    )
    first = control.review_result(
        "high-risk", "independent_reviewer-001", "accept", ["diff inspected"],
    )
    assert first["status"] == "review_required"
    with pytest.raises(GovernanceError):
        control.authorize_merge("high-risk", "repository-owner", True)
    final = control.review_result(
        "high-risk", "evidence_auditor-001", "accept", ["evidence references checked"],
    )
    assert final["status"] == "accepted"
    assert len(final["reviews"]) == 2


def test_critical_risk_requires_three_distinct_review_domains():
    control = MultiAgentGovernance()
    control.create_task("critical-risk", "Critical change", ["implementation"], risk="critical")
    task = control.assign_task("critical-risk")
    control.submit_result(
        "critical-risk", task["assigned_agent"], "Changed code",
        ["commit:critical"], ["src/critical.py"], "passed",
    )
    with pytest.raises(GovernanceError):
        control.review_result(
            "critical-risk", "documentarian-001", "accept", ["not an authorized reviewer"],
        )
    control.review_result(
        "critical-risk", "independent_reviewer-001", "accept", ["independent diff review"],
    )
    control.review_result(
        "critical-risk", "evidence_auditor-001", "accept", ["provenance review"],
    )
    final = control.review_result(
        "critical-risk", "security_reviewer-001", "accept", ["security review"],
    )
    assert final["status"] == "accepted"
    assert {item["reviewer_role"] for item in final["reviews"]} == {
        "independent_reviewer", "evidence_auditor", "security_reviewer",
    }


def test_risk_review_cannot_be_reused_by_the_same_reviewer():
    control = MultiAgentGovernance()
    control.create_task("duplicate-review", "Review once", ["documentation"], risk="high")
    task = control.assign_task("duplicate-review")
    control.submit_result(
        "duplicate-review", task["assigned_agent"], "Docs", ["commit:docs"],
        ["docs/guide.md"], "passed",
    )
    control.review_result(
        "duplicate-review", "independent_reviewer-001", "accept", ["first review"],
    )
    with pytest.raises(GovernanceError):
        control.review_result(
            "duplicate-review", "independent_reviewer-001", "accept", ["duplicate review"],
        )


def test_audit_detects_head_hash_mismatch():
    control = MultiAgentGovernance()
    control.create_task("tamper-head", "Audit head", ["documentation"])
    control._head_hash = "f" * 64
    assert control.audit()["integrity_valid"] is False


def test_high_risk_rejects_duplicate_review_domain_from_second_agent():
    control = MultiAgentGovernance(agent_count=20)
    control.create_task("duplicate-domain", "High risk", ["implementation"], risk="high")
    task = control.assign_task("duplicate-domain")
    control.submit_result(
        "duplicate-domain", task["assigned_agent"], "Changed code",
        ["commit:domain"], ["src/domain.py"], "passed",
    )
    control.review_result(
        "duplicate-domain", "independent_reviewer-001", "accept", ["first review"],
    )
    with pytest.raises(GovernanceError):
        control.review_result(
            "duplicate-domain", "independent_reviewer-002", "accept", ["duplicate domain"],
        )

import math
import pytest

from burhan.al_mizan import (
    AlMizanGovernance,
    EvidenceDecision,
    EvidenceItem,
)


def item(eid="e1", confidence=0.95, verified=True, superseded=False):
    return EvidenceItem(eid, "source:" + eid, "supporting quote", confidence, verified, superseded)


def test_accepts_current_verified_evidence():
    result = AlMizanGovernance().assess([item()])
    assert result.decision is EvidenceDecision.ACCEPT
    assert result.selected.evidence_id == "e1"
    assert result.eligible_count == 1


def test_abstains_when_evidence_is_missing_or_unverified():
    policy = AlMizanGovernance()
    assert policy.assess([]).decision is EvidenceDecision.ABSTAIN
    result = policy.assess([item(verified=False)])
    assert result.decision is EvidenceDecision.ABSTAIN
    assert result.selected is None


def test_abstains_on_superseded_or_low_confidence_evidence():
    result = AlMizanGovernance().assess([
        item("old", superseded=True),
        item("weak", confidence=0.79),
    ])
    assert result.decision is EvidenceDecision.ABSTAIN
    assert result.rejected_count == 2


def test_close_confidence_from_corroborating_sources_is_accepted():
    result = AlMizanGovernance(min_margin=0.1).assess([
        item("a", confidence=0.92),
        item("b", confidence=0.90),
    ])
    assert result.decision is EvidenceDecision.ACCEPT
    assert result.selected.evidence_id == "a"
    assert result.eligible_count == 2


def test_reports_conflict_only_for_explicit_support_and_contradiction():
    result = AlMizanGovernance().assess([
        EvidenceItem("support", "source:support", "valve is closed", 0.92, True,
                     claim="The valve is closed", relation="supports"),
        EvidenceItem("oppose", "source:oppose", "valve is open", 0.90, True,
                     claim="The valve is closed", relation="contradicts"),
    ], claim="The valve is closed")
    assert result.decision is EvidenceDecision.CONFLICT
    assert result.selected is None


def test_contradictory_evidence_alone_does_not_accept_claim():
    result = AlMizanGovernance().assess([
        EvidenceItem("oppose", "source:oppose", "valve is open", 0.95, True,
                     claim="The valve is closed", relation="contradicts"),
    ], claim="The valve is closed")
    assert result.decision is EvidenceDecision.ABSTAIN


def test_insufficient_evidence_does_not_create_conflict():
    result = AlMizanGovernance().assess([
        EvidenceItem("support", "source:support", "valve closed", 0.91, True,
                     claim="The valve is closed"),
        EvidenceItem("unknown", "source:unknown", "unclear", 0.90, True,
                     claim="The valve is closed", relation="insufficient"),
    ], claim="The valve is closed")
    assert result.decision is EvidenceDecision.ACCEPT
    assert result.selected.evidence_id == "support"


def test_selects_clear_winner_deterministically():
    result = AlMizanGovernance().assess([
        item("lower", confidence=0.82),
        item("winner", confidence=0.98),
    ])
    assert result.decision is EvidenceDecision.ACCEPT
    assert result.selected.evidence_id == "winner"


@pytest.mark.parametrize("value", [True, False])
@pytest.mark.parametrize("name", ["min_confidence", "min_margin"])
def test_rejects_boolean_policy_thresholds(value, name):
    with pytest.raises(TypeError):
        AlMizanGovernance(**{name: value})


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf"), -0.1, 1.1])
def test_rejects_invalid_confidence(value):
    with pytest.raises(ValueError):
        AlMizanGovernance().assess([item(confidence=value)])


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -0.01, 1.01])
def test_rejects_invalid_policy_threshold(value):
    with pytest.raises(ValueError):
        AlMizanGovernance(min_confidence=value)


def test_rejects_non_boolean_trust_flags():
    with pytest.raises(TypeError):
        AlMizanGovernance().assess([
            EvidenceItem("e", "src", "quote", 0.9, "yes")
        ])


def test_unverified_evidence_can_only_be_allowed_explicitly():
    result = AlMizanGovernance(require_verified=False).assess([
        item(verified=False)
    ])
    assert result.decision is EvidenceDecision.ACCEPT


def test_claim_binding_excludes_evidence_for_another_claim():
    matching = EvidenceItem("match", "source:match", "quote", 0.91, True, claim="The gate is open")
    unrelated = EvidenceItem("other", "source:other", "quote", 0.99, True, claim="The gate is closed")
    result = AlMizanGovernance().assess([unrelated, matching], claim="  THE gate   is open ")
    assert result.decision is EvidenceDecision.ACCEPT
    assert result.selected.evidence_id == "match"
    assert result.eligible_count == 1
    assert result.rejected_count == 1


def test_claim_binding_abstains_when_no_evidence_matches():
    result = AlMizanGovernance().assess(
        [EvidenceItem("e", "src", "quote", 0.99, True, claim="different claim")],
        claim="requested claim",
    )
    assert result.decision is EvidenceDecision.ABSTAIN
    assert result.selected is None
    assert result.rejected_count == 1
    assert result.reason == "no_current_verified_evidence_bound_to_claim_meets_threshold"


def test_claim_binding_rejects_unbound_evidence():
    result = AlMizanGovernance().assess([item()], claim="specific claim")
    assert result.decision is EvidenceDecision.ABSTAIN
    assert result.rejected_count == 1


def test_duplicate_evidence_ids_are_rejected():
    with pytest.raises(ValueError, match="unique"):
        AlMizanGovernance().assess([item("same"), item("same")])


@pytest.mark.parametrize("claim", ["", "   "])
def test_claim_binding_rejects_empty_claim(claim):
    with pytest.raises(ValueError, match="claim"):
        AlMizanGovernance().assess([item()], claim=claim)


def test_legacy_unbound_assessment_remains_compatible():
    assert AlMizanGovernance().assess([item()]).decision is EvidenceDecision.ACCEPT


def test_unbound_evidence_with_different_claims_abstains():
    result = AlMizanGovernance().assess([
        EvidenceItem("open", "source:open", "open", 0.96, True, claim="Gate is open"),
        EvidenceItem("closed", "source:closed", "closed", 0.95, True, claim="Gate is closed"),
    ])
    assert result.decision is EvidenceDecision.ABSTAIN
    assert result.reason == "eligible_evidence_is_not_bound_to_one_common_claim"


@pytest.mark.parametrize("relation", ["unknown", "", "SUPPORTS"])
def test_rejects_unknown_evidence_relations(relation):
    with pytest.raises(ValueError, match="relation"):
        AlMizanGovernance().assess([
            EvidenceItem("e", "src", "quote", 0.9, True, relation=relation)
        ])

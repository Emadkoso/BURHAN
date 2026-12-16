import pytest

from sentience.al_mizan import AlMizanGovernance, EvidenceItem
from sentience.verification import verify


CLAIM = "The account holder lives in Amman"


def evidence(
    claim=CLAIM,
    *,
    source="independently_checked:record-1",
    confidence=0.95,
    verified=True,
    superseded=False,
):
    return EvidenceItem(
        "evidence-1", source, "supporting source excerpt",
        confidence, verified, superseded, claim,
    )


def test_rejects_claim_when_no_evidence_is_bound_to_it():
    result = verify(CLAIM, [])
    assert result == {
        "status": "rejected",
        "source": None,
        "rejection_reason": "no_evidence_bound_to_exact_claim",
    }


def test_rejects_evidence_bound_to_a_different_claim():
    result = verify(CLAIM, [evidence(claim="A different statement")])
    assert result["status"] == "rejected"
    assert result["source"] is None
    assert result["rejection_reason"] == "no_evidence_bound_to_exact_claim"


def test_rejects_unverified_or_superseded_evidence():
    for item in (evidence(verified=False), evidence(superseded=True)):
        result = verify(CLAIM, [item])
        assert result["status"] == "rejected"
        assert result["source"] is None
        assert result["rejection_reason"] == "no_current_verified_evidence_meets_threshold"


def test_rejects_low_confidence_evidence():
    result = verify(CLAIM, [evidence(confidence=0.79)])
    assert result["status"] == "rejected"
    assert result["source"] is None


def test_accepts_exactly_bound_current_verified_evidence():
    result = verify(CLAIM, [evidence()])
    assert result == {
        "status": "accepted",
        "source": "independently_checked:record-1",
        "rejection_reason": None,
    }


def test_claim_binding_normalizes_unicode_and_whitespace_only():
    result = verify(
        "  THE account   holder lives in Amman ",
        [evidence(claim="the account holder lives in Amman")],
    )
    assert result["status"] == "accepted"


def test_close_conflicting_evidence_is_rejected():
    result = verify(CLAIM, [
        evidence(source="source-a", confidence=0.92),
        EvidenceItem(
            "evidence-2", "source-b", "conflicting excerpt",
            0.88, True, False, CLAIM,
        ),
    ], governance=AlMizanGovernance(min_margin=0.1))
    assert result["status"] == "rejected"
    assert result["source"] is None
    assert result["rejection_reason"] == "top_evidence_confidence_margin_too_small"


@pytest.mark.parametrize("claim", ["", "   ", None])
def test_rejects_empty_claim(claim):
    with pytest.raises(ValueError):
        verify(claim, [])

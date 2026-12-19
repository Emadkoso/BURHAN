import pytest

from burhan.al_mizan import AlMizanGovernance, EvidenceItem
from burhan.verification import verify


CLAIM = "The account holder lives in Amman"


def evidence(
    claim=CLAIM,
    *,
    quote="Residence field: Amman",
    source="independently_checked:record-1",
    confidence=0.95,
    verified=True,
    superseded=False,
):
    return EvidenceItem(
        "evidence-1", source, quote,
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


@pytest.mark.parametrize(
    "quote",
    [
        "Residence field: Amman",
        "The account holder owns a souvenir mug printed with Amman",
    ],
)
def test_metadata_eligible_quote_is_not_accepted_without_semantic_check(quote):
    result = verify(CLAIM, [evidence(quote=quote)])
    assert result == {
        "status": "capability_limited",
        "source": "independently_checked:record-1",
        "rejection_reason": "semantic_verification_unavailable",
    }


def test_claim_binding_normalizes_unicode_and_whitespace_only():
    result = verify(
        "  THE account   holder lives in Amman ",
        [evidence(claim="the account holder lives in Amman")],
    )
    assert result["status"] == "capability_limited"
    assert result["rejection_reason"] == "semantic_verification_unavailable"


def test_close_conflicting_evidence_is_rejected():
    result = verify(CLAIM, [
        evidence(source="source-a", confidence=0.92),
        EvidenceItem(
            "evidence-2", "source-b", "conflicting excerpt",
            0.88, True, False, CLAIM, relation="contradicts",
        ),
    ], governance=AlMizanGovernance(min_margin=0.1))
    assert result["status"] == "rejected"
    assert result["source"] is None
    assert result["rejection_reason"] == "eligible_evidence_contains_support_and_contradiction"


@pytest.mark.parametrize("claim", ["", "   ", None])
def test_rejects_empty_claim(claim):
    with pytest.raises(ValueError):
        verify(claim, [])

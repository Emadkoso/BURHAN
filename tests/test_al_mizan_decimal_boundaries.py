"""Regression tests for exact decimal confidence and margin boundaries."""
from __future__ import annotations

import json
import random
from decimal import Decimal

from burhan.al_mizan import AlMizanGovernance, EvidenceDecision, EvidenceItem

CLAIM = "decimal-boundary-regression"


def assess_pair(high: float, low: float):
    """Use unknown stance so the confidence-margin path is exercised."""
    governance = AlMizanGovernance()
    items = [
        EvidenceItem("high", "source-high", "higher confidence evidence", high,
                     True, claim=CLAIM, stance="unknown"),
        EvidenceItem("low", "source-low", "lower confidence evidence", low,
                     True, claim=CLAIM, stance="unknown"),
    ]
    return governance.assess(items, claim=CLAIM)


def test_exact_point_one_margin_is_accepted_for_common_pairs():
    for high, low in ((0.90, 0.80), (0.95, 0.85)):
        assert assess_pair(high, low).decision is EvidenceDecision.ACCEPT


def test_exact_point_one_margin_below_confidence_floor_abstains():
    assert assess_pair(0.70, 0.60).decision is EvidenceDecision.ABSTAIN


def test_margin_below_and_above_boundary():
    assert assess_pair(0.900, 0.801).decision is EvidenceDecision.CONFLICT
    assert assess_pair(0.901, 0.800).decision is EvidenceDecision.ACCEPT


def test_min_confidence_boundary_is_inclusive():
    governance = AlMizanGovernance()
    at_floor = EvidenceItem("at", "source", "at threshold", 0.80, True,
                            claim=CLAIM, stance="unknown")
    below_floor = EvidenceItem("below", "source", "below threshold", 0.799, True,
                               claim=CLAIM, stance="unknown")
    assert governance.assess([at_floor], claim=CLAIM).decision is EvidenceDecision.ACCEPT
    assert governance.assess([below_floor], claim=CLAIM).decision is EvidenceDecision.ABSTAIN


def test_two_hundred_seeded_decimal_margin_pairs():
    rng = random.Random(20261221)
    governance = AlMizanGovernance()
    gaps = (Decimal("0.099"), Decimal("0.100"), Decimal("0.101"))
    for index in range(200):
        gap = gaps[index % len(gaps)]
        low = Decimal("0.800") + Decimal(rng.randrange(100)) / Decimal("1000")
        high = low + gap
        assert high <= Decimal("1.000")
        items = [
            EvidenceItem("h-%03d" % index, "source-h", "high", float(high),
                         True, claim=CLAIM, stance="unknown"),
            EvidenceItem("l-%03d" % index, "source-l", "low", float(low),
                         True, claim=CLAIM, stance="unknown"),
        ]
        expected = (EvidenceDecision.CONFLICT
                    if high - low < Decimal("0.100")
                    else EvidenceDecision.ACCEPT)
        actual = governance.assess(items, claim=CLAIM).decision
        assert actual is expected, {
            "index": index, "high": str(high), "low": str(low),
            "gap": str(high - low), "expected": expected.value,
            "actual": actual.value,
        }


def test_decision_is_stable_after_json_save_and_reload(tmp_path):
    original = [
        {"evidence_id": "persist-high", "source": "source-h",
         "quote": "high", "confidence": 0.95, "verified": True,
         "claim": CLAIM, "stance": "unknown"},
        {"evidence_id": "persist-low", "source": "source-l",
         "quote": "low", "confidence": 0.85, "verified": True,
         "claim": CLAIM, "stance": "unknown"},
    ]
    governance = AlMizanGovernance()
    before = governance.assess(
        [EvidenceItem(**row) for row in original], claim=CLAIM
    ).decision
    state_path = tmp_path / "al-mizan-evidence.json"
    state_path.write_text(json.dumps(original, sort_keys=True), encoding="utf-8")
    restored_rows = json.loads(state_path.read_text(encoding="utf-8"))
    after = governance.assess(
        [EvidenceItem(**row) for row in restored_rows], claim=CLAIM
    ).decision
    assert before is EvidenceDecision.ACCEPT
    assert after is before

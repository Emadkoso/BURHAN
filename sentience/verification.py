"""Claim-level verification gate for evidence-backed model outputs.

This module does not discover sources, prove source authenticity, or establish
objective truth. The host supplies evidence and independently attests whether
each source was checked. Metadata eligibility alone is not semantic support.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Iterable, Optional

from sentience.al_mizan import (
    AlMizanGovernance,
    EvidenceDecision,
    EvidenceItem,
)


def _normalize_claim(claim: str) -> str:
    """Normalize whitespace and Unicode for exact-text claim binding only."""
    return re.sub(r"\\s+", " ", unicodedata.normalize("NFKC", claim)).strip().casefold()


def verify(
    claim: str,
    evidence: Iterable[EvidenceItem],
    governance: Optional[AlMizanGovernance] = None,
) -> dict:
    """Return a fail-closed decision for one exact claim.

    EvidenceItem.claim must match the supplied claim after conservative
    Unicode/whitespace normalization. The current implementation checks
    metadata and exact claim binding only. Since no semantic entailment checker
    is available, metadata-eligible evidence returns capability_limited rather
    than accepted. A trusted host remains responsible for source validation.
    """
    if not isinstance(claim, str) or not claim.strip():
        raise ValueError("claim must be a non-empty string")
    if evidence is None:
        raise TypeError("evidence cannot be None")
    items = list(evidence)
    for item in items:
        AlMizanGovernance._validate_item(item)

    target = _normalize_claim(claim)
    bound = [
        item for item in items
        if item.claim and _normalize_claim(item.claim) == target
    ]
    if not bound:
        return {
            "status": "rejected",
            "source": None,
            "rejection_reason": "no_evidence_bound_to_exact_claim",
        }

    policy = governance or AlMizanGovernance()
    assessment = policy.assess(bound)
    if assessment.decision is not EvidenceDecision.ACCEPT or assessment.selected is None:
        return {
            "status": "rejected",
            "source": None,
            "rejection_reason": assessment.reason,
        }

    # Metadata acceptance is not proof that the quote entails the claim.
    # Fail closed until an independently evaluated semantic checker exists.
    return {
        "status": "capability_limited",
        "source": assessment.selected.source,
        "rejection_reason": "semantic_verification_unavailable",
    }

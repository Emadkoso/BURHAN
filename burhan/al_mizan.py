"""AL-MIZAN: deterministic evidence and answerability governance.

This module does not discover truth. It evaluates caller-supplied evidence
metadata and returns an auditable accept/abstain/conflict decision.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum
from typing import Iterable, Optional


class EvidenceDecision(str, Enum):
    ACCEPT = "accept"
    ABSTAIN = "abstain"
    CONFLICT = "conflict"


class EvidenceRelation(str, Enum):
    SUPPORTS = "supports"
    CONTRADICTS = "contradicts"
    INSUFFICIENT = "insufficient"


@dataclass(frozen=True)
class EvidenceItem:
    """A claim-supporting evidence record supplied by a trusted host.

    verified must mean that the host has independently checked the source;
    it must never be set merely because a model asserted it.
    """

    evidence_id: str
    source: str
    quote: str
    confidence: float
    verified: bool
    superseded: bool = False
    claim: str = ""
    relation: str = "supports"


@dataclass(frozen=True)
class EvidenceAssessment:
    decision: EvidenceDecision
    selected: Optional[EvidenceItem]
    eligible_count: int
    rejected_count: int
    reason: str


class AlMizanGovernance:
    """Fail-closed policy for evidence-backed answerability decisions."""

    def __init__(
        self,
        min_confidence: float = 0.8,
        min_margin: float = 0.1,
        require_verified: bool = True,
    ) -> None:
        self.min_confidence = self._unit_interval(min_confidence, "min_confidence")
        # Kept for constructor compatibility; confidence proximity alone
        # is not evidence of contradiction.
        self.min_margin = self._unit_interval(min_margin, "min_margin")
        if not isinstance(require_verified, bool):
            raise TypeError("require_verified must be a bool")
        self.require_verified = require_verified

    @staticmethod
    def _unit_interval(value: float, name: str) -> float:
        if isinstance(value, bool):
            raise TypeError("%s must be numeric, not bool" % name)
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("%s must be a finite number between 0 and 1" % name) from exc
        if not math.isfinite(number) or not 0.0 <= number <= 1.0:
            raise ValueError("%s must be a finite number between 0 and 1" % name)
        return number

    @staticmethod
    def _validate_item(item: EvidenceItem) -> None:
        if not isinstance(item, EvidenceItem):
            raise TypeError("evidence items must be EvidenceItem instances")
        if not isinstance(item.evidence_id, str) or not item.evidence_id.strip():
            raise ValueError("evidence_id must be non-empty")
        if not isinstance(item.source, str) or not item.source.strip():
            raise ValueError("source must be non-empty")
        if not isinstance(item.quote, str) or not item.quote.strip():
            raise ValueError("quote must be non-empty")
        if not isinstance(item.verified, bool) or not isinstance(item.superseded, bool):
            raise TypeError("verified and superseded must be bool values")
        if not isinstance(item.claim, str):
            raise TypeError("claim must be a string")
        if item.relation not in ("supports", "contradicts", "insufficient"):
            raise ValueError("relation must be supports, contradicts, or insufficient")
        if isinstance(item.confidence, bool) or not isinstance(item.confidence, (int, float)):
            raise TypeError("confidence must be an int or float")
        AlMizanGovernance._unit_interval(item.confidence, "confidence")

    @staticmethod
    def _normalize_claim(claim: str) -> str:
        """Normalize whitespace and case only; do not use fuzzy semantic matching."""
        return " ".join(claim.split()).casefold()

    def assess(
        self,
        evidence: Iterable[EvidenceItem],
        claim: Optional[str] = None,
    ) -> EvidenceAssessment:
        """Assess evidence without inventing facts or consulting a language model.

        When a target claim is supplied, only evidence explicitly bound to that
        exact claim (after whitespace/case normalization) is eligible.
        Evidence IDs must be unique. Conflict requires eligible records bound
        to the same claim with explicit SUPPORTS and CONTRADICTS relations.
        Confidence proximity alone is not contradiction; relation metadata is
        supplied by the host and semantic entailment is not inferred here.
        """
        if evidence is None:
            raise TypeError("evidence cannot be None")
        if claim is not None and (not isinstance(claim, str) or not claim.strip()):
            raise ValueError("claim must be a non-empty string when supplied")
        items = list(evidence)
        for item in items:
            self._validate_item(item)

        evidence_ids = [item.evidence_id for item in items]
        if len(evidence_ids) != len(set(evidence_ids)):
            raise ValueError("evidence_id values must be unique within an assessment")

        normalized_claim = self._normalize_claim(claim) if claim is not None else None
        eligible = [
            item for item in items
            if not item.superseded
            and item.confidence >= self.min_confidence
            and (item.verified or not self.require_verified)
            and (
                normalized_claim is None
                or (
                    bool(item.claim.strip())
                    and self._normalize_claim(item.claim) == normalized_claim
                )
            )
        ]
        rejected = len(items) - len(eligible)
        if not eligible:
            reason = (
                "no_current_verified_evidence_bound_to_claim_meets_threshold"
                if normalized_claim is not None
                else "no_current_verified_evidence_meets_threshold"
            )
            return EvidenceAssessment(
                EvidenceDecision.ABSTAIN, None, 0, rejected, reason,
            )

        claim_groups = {self._normalize_claim(item.claim) for item in eligible}
        if len(claim_groups) > 1:
            return EvidenceAssessment(
                EvidenceDecision.ABSTAIN, None, len(eligible), rejected,
                "eligible_evidence_is_not_bound_to_one_common_claim",
            )

        supporting = [item for item in eligible if item.relation == "supports"]
        contradicting = [item for item in eligible if item.relation == "contradicts"]

        if supporting and contradicting:
            return EvidenceAssessment(
                EvidenceDecision.CONFLICT, None, len(eligible), rejected,
                "eligible_evidence_contains_support_and_contradiction",
            )

        if not supporting:
            reason = (
                "eligible_evidence_only_contradicts_claim"
                if contradicting else "eligible_evidence_is_insufficient"
            )
            return EvidenceAssessment(
                EvidenceDecision.ABSTAIN, None, len(eligible), rejected, reason,
            )

        # Close confidence values among corroborating sources are not conflict.
        ranked = sorted(supporting, key=lambda item: (-item.confidence, item.evidence_id))
        return EvidenceAssessment(
            EvidenceDecision.ACCEPT, ranked[0], len(eligible), rejected,
            "strongest_current_verified_supporting_evidence_selected",
        )

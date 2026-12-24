"""Deterministic completeness review for causal evidence; never establishes causality."""
from dataclasses import dataclass
from typing import Tuple


REVIEW_DIMENSIONS = (
    "TEMPORAL_ORDER",
    "IDENTIFICATION_DESIGN",
    "CONFOUNDING",
    "MEASUREMENT_VALIDITY",
    "SELECTION_BIAS",
    "ALTERNATIVE_EXPLANATIONS",
    "ROBUSTNESS",
    "SCOPE_AND_TRANSPORTABILITY",
)
REVIEW_OUTCOMES = ("ADDRESSED", "NOT_ADDRESSED", "UNKNOWN", "CONTRADICTED")
REVIEW_DECISIONS = (
    "READY_FOR_INDEPENDENT_REVIEW",
    "INSUFFICIENT_EVIDENCE",
    "CONFLICTED_EVIDENCE",
)


@dataclass(frozen=True)
class CausalReviewItem:
    dimension: str
    outcome: str
    evidence_refs: Tuple[str, ...] = ()
    reviewer_ref: str = ""
    rationale: str = ""

    def __post_init__(self):
        if self.dimension not in REVIEW_DIMENSIONS:
            raise ValueError("unsupported causal review dimension")
        if self.outcome not in REVIEW_OUTCOMES:
            raise ValueError("unsupported causal review outcome")
        if not isinstance(self.evidence_refs, tuple):
            raise TypeError("evidence_refs must be a tuple")
        if any(not isinstance(ref, str) or not ref.strip() for ref in self.evidence_refs):
            raise ValueError("evidence_refs must contain non-empty strings")
        if len(self.evidence_refs) != len(set(self.evidence_refs)):
            raise ValueError("evidence_refs must be unique")
        if not isinstance(self.reviewer_ref, str) or not isinstance(self.rationale, str):
            raise TypeError("reviewer_ref and rationale must be strings")
        if self.outcome in ("ADDRESSED", "CONTRADICTED") and (not self.evidence_refs or not self.reviewer_ref.strip()):
            raise ValueError("ADDRESSED and CONTRADICTED require evidence and reviewer references")


@dataclass(frozen=True)
class CausalReviewDecision:
    link_id: str
    decision: str
    missing_dimensions: Tuple[str, ...]
    conflicted_dimensions: Tuple[str, ...]
    reviewed_dimensions: Tuple[str, ...]
    warning: str = (
        "Completeness review only; this decision does not validate assumptions, "
        "identify a causal effect, or establish that the causal claim is true."
    )


def evaluate_causal_review(link_id: str, items: Tuple[CausalReviewItem, ...]) -> CausalReviewDecision:
    """Assess review completeness; never mutates or promotes the supplied causal link."""
    if not isinstance(link_id, str) or not link_id.strip():
        raise ValueError("link_id is required")
    if not isinstance(items, tuple):
        raise TypeError("items must be a tuple")
    if any(not isinstance(item, CausalReviewItem) for item in items):
        raise TypeError("items must contain CausalReviewItem values")
    dimensions = [item.dimension for item in items]
    if len(dimensions) != len(set(dimensions)):
        raise ValueError("each review dimension may appear only once")
    by_dimension = {item.dimension: item for item in items}
    conflicted = tuple(
        name for name in REVIEW_DIMENSIONS
        if name in by_dimension and by_dimension[name].outcome == "CONTRADICTED"
    )
    missing = tuple(
        name for name in REVIEW_DIMENSIONS
        if name not in by_dimension or by_dimension[name].outcome != "ADDRESSED"
    )
    if conflicted:
        decision = "CONFLICTED_EVIDENCE"
    elif missing:
        decision = "INSUFFICIENT_EVIDENCE"
    else:
        decision = "READY_FOR_INDEPENDENT_REVIEW"
    reviewed = tuple(name for name in REVIEW_DIMENSIONS if name in by_dimension)
    return CausalReviewDecision(
        link_id=link_id,
        decision=decision,
        missing_dimensions=missing,
        conflicted_dimensions=conflicted,
        reviewed_dimensions=reviewed,
    )

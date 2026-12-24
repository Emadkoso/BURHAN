"""Pre-execution experiment design review and transparent active-learning ranking.

This module plans and prioritizes experiments only. It does not execute actions,
collect observations, grant approvals, or promote hypotheses/knowledge.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional, Tuple


DESIGN_DIMENSIONS = (
    "CONTROL_COMPARISON",
    "OUTCOME_MEASUREMENT",
    "CONFOUNDERS",
    "SAMPLE_SIZE",
    "SUCCESS_FAILURE_CRITERIA",
    "STOPPING_RULE",
    "RISK_ASSESSMENT",
    "PREREGISTRATION",
)
DESIGN_OUTCOMES = ("ADDRESSED", "NOT_ADDRESSED", "UNKNOWN", "CONTRADICTED")
DESIGN_DECISIONS = (
    "READY_FOR_INDEPENDENT_REVIEW",
    "INSUFFICIENT_DESIGN",
    "CONFLICTED_DESIGN",
)


def _required_text(name: str, value: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(name + " must be a non-empty string")


def _utc_timestamp(name: str, value: str) -> datetime:
    _required_text(name, value)
    if not value.endswith("Z") or "T" not in value:
        raise ValueError(name + " must be a UTC timestamp ending in Z")
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError as exc:
        raise ValueError(name + " must be a valid ISO-8601 timestamp") from exc
    if parsed.utcoffset() != timezone.utc.utcoffset(parsed):
        raise ValueError(name + " must use UTC")
    return parsed


def _text_tuple(name: str, values: Tuple[str, ...], allow_empty: bool = False) -> None:
    if not isinstance(values, tuple):
        raise TypeError(name + " must be a tuple")
    if not allow_empty and not values:
        raise ValueError(name + " must not be empty")
    if any(not isinstance(value, str) or not value.strip() for value in values):
        raise ValueError(name + " must contain non-empty strings")
    if len(values) != len(set(values)):
        raise ValueError(name + " entries must be unique")


@dataclass(frozen=True)
class ExperimentDesign:
    """Immutable, preregisterable plan; approval is always required before execution."""
    experiment_id: str
    hypothesis_ref: str
    objective: str
    target_population: str
    intervention: str
    comparator: str
    primary_outcome: str
    measurement_method: str
    independent_variables: Tuple[str, ...]
    controlled_variables: Tuple[str, ...]
    potential_confounders: Tuple[str, ...]
    confounder_mitigations: Tuple[str, ...]
    success_criteria: Tuple[str, ...]
    failure_criteria: Tuple[str, ...]
    sample_size: int
    sample_size_rationale: str
    stopping_rule: str
    risk_assessment: str
    preregistered_at: str
    approval_required: bool = True

    def __post_init__(self):
        for name in (
            "experiment_id", "hypothesis_ref", "objective", "target_population",
            "intervention", "comparator", "primary_outcome", "measurement_method",
            "sample_size_rationale", "stopping_rule", "risk_assessment",
        ):
            _required_text(name, getattr(self, name))
        for name in (
            "independent_variables", "controlled_variables", "potential_confounders",
            "confounder_mitigations", "success_criteria", "failure_criteria",
        ):
            _text_tuple(name, getattr(self, name), allow_empty=(name == "controlled_variables"))
        if len(self.potential_confounders) != len(self.confounder_mitigations):
            raise ValueError("each potential confounder requires a corresponding mitigation")
        if isinstance(self.sample_size, bool) or not isinstance(self.sample_size, int) or self.sample_size < 1:
            raise ValueError("sample_size must be a positive integer")
        _utc_timestamp("preregistered_at", self.preregistered_at)
        if self.approval_required is not True:
            raise ValueError("approval_required must remain True")


@dataclass(frozen=True)
class ExperimentDesignReviewItem:
    dimension: str
    outcome: str
    evidence_refs: Tuple[str, ...] = ()
    reviewer_ref: str = ""
    rationale: str = ""

    def __post_init__(self):
        if self.dimension not in DESIGN_DIMENSIONS:
            raise ValueError("unsupported experiment design dimension")
        if self.outcome not in DESIGN_OUTCOMES:
            raise ValueError("unsupported experiment design outcome")
        _text_tuple("evidence_refs", self.evidence_refs, allow_empty=True)
        if not isinstance(self.reviewer_ref, str) or not isinstance(self.rationale, str):
            raise TypeError("reviewer_ref and rationale must be strings")
        if self.outcome in ("ADDRESSED", "CONTRADICTED") and (
            not self.evidence_refs or not self.reviewer_ref.strip()
        ):
            raise ValueError("ADDRESSED and CONTRADICTED require evidence and reviewer references")


@dataclass(frozen=True)
class ExperimentDesignReview:
    experiment_id: str
    decision: str
    missing_dimensions: Tuple[str, ...]
    conflicted_dimensions: Tuple[str, ...]
    reviewed_dimensions: Tuple[str, ...]
    warning: str = (
        "Completeness review only; readiness does not approve, execute, validate, "
        "or establish the result of an experiment."
    )


def evaluate_experiment_design(
    design: ExperimentDesign,
    items: Tuple[ExperimentDesignReviewItem, ...],
) -> ExperimentDesignReview:
    """Evaluate review completeness; never executes or authorizes the design."""
    if not isinstance(design, ExperimentDesign):
        raise TypeError("design must be ExperimentDesign")
    if not isinstance(items, tuple):
        raise TypeError("items must be a tuple")
    if any(not isinstance(item, ExperimentDesignReviewItem) for item in items):
        raise TypeError("items must contain ExperimentDesignReviewItem values")
    dimensions = tuple(item.dimension for item in items)
    if len(dimensions) != len(set(dimensions)):
        raise ValueError("each design dimension may appear only once")
    by_dimension = {item.dimension: item for item in items}
    conflicted = tuple(
        dimension for dimension in DESIGN_DIMENSIONS
        if dimension in by_dimension and by_dimension[dimension].outcome == "CONTRADICTED"
    )
    missing = tuple(
        dimension for dimension in DESIGN_DIMENSIONS
        if dimension not in by_dimension or by_dimension[dimension].outcome != "ADDRESSED"
    )
    decision = (
        "CONFLICTED_DESIGN" if conflicted else
        "INSUFFICIENT_DESIGN" if missing else
        "READY_FOR_INDEPENDENT_REVIEW"
    )
    reviewed = tuple(dimension for dimension in DESIGN_DIMENSIONS if dimension in by_dimension)
    return ExperimentDesignReview(
        design.experiment_id, decision, missing, conflicted, reviewed
    )


@dataclass(frozen=True)
class ExperimentCandidate:
    """Normalized decision inputs for comparing candidate experiments."""
    candidate_id: str
    hypothesis_ref: str
    scope: str
    expected_information_gain: float
    estimated_cost: float
    risk: float
    feasibility: float

    def __post_init__(self):
        for name in ("candidate_id", "hypothesis_ref", "scope"):
            _required_text(name, getattr(self, name))
        for name in ("expected_information_gain", "estimated_cost", "risk", "feasibility"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise TypeError(name + " must be numeric")
            if not 0.0 <= value <= 1.0:
                raise ValueError(name + " must be between 0 and 1")


@dataclass(frozen=True)
class RankedExperiment:
    candidate: ExperimentCandidate
    priority_score: float
    ranking_method: str = (
        "heuristic = information_gain * feasibility "
        "- cost_weight * estimated_cost - risk_weight * risk"
    )
    warning: str = (
        "Priority is a transparent heuristic, not a probability, causal estimate, "
        "safety certification, or execution authorization."
    )


def rank_experiments(
    candidates: Tuple[ExperimentCandidate, ...],
    cost_weight: float = 0.25,
    risk_weight: float = 0.5,
) -> Tuple[RankedExperiment, ...]:
    """Rank candidates deterministically using declared normalized inputs and weights."""
    if not isinstance(candidates, tuple):
        raise TypeError("candidates must be a tuple")
    if any(not isinstance(item, ExperimentCandidate) for item in candidates):
        raise TypeError("candidates must contain ExperimentCandidate values")
    ids = tuple(item.candidate_id for item in candidates)
    if len(ids) != len(set(ids)):
        raise ValueError("candidate_id values must be unique")
    for name, weight in (("cost_weight", cost_weight), ("risk_weight", risk_weight)):
        if isinstance(weight, bool) or not isinstance(weight, (int, float)):
            raise TypeError(name + " must be numeric")
        if not 0.0 <= weight <= 1.0:
            raise ValueError(name + " must be between 0 and 1")
    scored = []
    for candidate in candidates:
        score = (
            candidate.expected_information_gain * candidate.feasibility
            - cost_weight * candidate.estimated_cost
            - risk_weight * candidate.risk
        )
        scored.append(RankedExperiment(candidate, score))
    return tuple(sorted(scored, key=lambda item: (-item.priority_score, item.candidate.candidate_id)))

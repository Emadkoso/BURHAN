"""Hypothesis and prediction contracts for testable reasoning."""
from dataclasses import dataclass
from typing import Optional, Tuple


@dataclass(frozen=True)
class Hypothesis:
    hypothesis_id: str
    proposition: str
    supporting_evidence: Tuple[str, ...] = ()
    contradicting_evidence: Tuple[str, ...] = ()
    assumptions: Tuple[str, ...] = ()
    prediction_refs: Tuple[str, ...] = ()
    status: str = "PROPOSED"

    def __post_init__(self):
        if not self.hypothesis_id.strip() or not self.proposition.strip():
            raise ValueError("hypothesis_id and proposition are required")
        if self.status not in ("PROPOSED", "SUPPORTED", "REJECTED", "INCONCLUSIVE"):
            raise ValueError("unsupported hypothesis status")


@dataclass(frozen=True)
class Prediction:
    prediction_id: str
    hypothesis_ref: str
    expected_observation: str
    evaluation_criteria: Tuple[str, ...] = ()
    probability: Optional[float] = None
    scope: Optional[str] = None

    def __post_init__(self):
        if not self.prediction_id.strip() or not self.hypothesis_ref.strip():
            raise ValueError("prediction_id and hypothesis_ref are required")
        if not self.expected_observation.strip():
            raise ValueError("expected_observation is required")
        if self.probability is not None and not 0.0 <= self.probability <= 1.0:
            raise ValueError("probability must be between 0 and 1")

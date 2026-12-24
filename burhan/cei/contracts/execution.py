"""Experiment, execution, verification and learning proposal contracts."""
from dataclasses import dataclass
from typing import Optional, Tuple


@dataclass(frozen=True)
class ExperimentPlan:
    experiment_id: str
    objective: str
    hypothesis_refs: Tuple[str, ...] = ()
    procedure: Tuple[str, ...] = ()
    expected_information_gain: Optional[float] = None
    estimated_cost: Optional[float] = None
    risk_level: str = "low"
    requires_approval: bool = True

    def __post_init__(self):
        if not self.experiment_id.strip() or not self.objective.strip():
            raise ValueError("experiment_id and objective are required")
        for name in ("expected_information_gain", "estimated_cost"):
            value = getattr(self, name)
            if value is not None and value < 0:
                raise ValueError(name + " must be non-negative")
        if self.risk_level not in ("low", "medium", "high", "critical"):
            raise ValueError("unsupported risk_level")


@dataclass(frozen=True)
class ExecutionEvidence:
    task_id: str
    action: str
    status: str
    verification_status: str = "NOT_CHECKED"
    output_reference: Optional[str] = None
    error_code: Optional[str] = None
    started_at: Optional[str] = None
    completed_at: Optional[str] = None

    def __post_init__(self):
        if not self.task_id.strip() or not self.action.strip():
            raise ValueError("task_id and action are required")
        if self.status not in ("EXECUTED", "FAILED", "BLOCKED"):
            raise ValueError("unsupported execution status")
        if self.verification_status not in (
            "NOT_CHECKED", "VERIFIED", "REJECTED", "INCONCLUSIVE"
        ):
            raise ValueError("unsupported verification_status")
        if self.status != "EXECUTED" and self.verification_status == "VERIFIED":
            raise ValueError("non-executed actions cannot be verified as executed")
        if self.verification_status == "VERIFIED" and not self.output_reference:
            raise ValueError("verified execution requires an output reference")


@dataclass(frozen=True)
class VerificationReport:
    task_id: str
    status: str
    success_criteria_met: bool
    evidence_refs: Tuple[str, ...] = ()
    limitations: Tuple[str, ...] = ()
    verifier_id: Optional[str] = None

    def __post_init__(self):
        if not self.task_id.strip():
            raise ValueError("task_id is required")
        if self.status not in ("VERIFIED", "REJECTED", "INCONCLUSIVE"):
            raise ValueError("unsupported verification status")
        if self.status != "VERIFIED" and self.success_criteria_met:
            raise ValueError("success criteria cannot be met by a non-verified report")
        if self.status == "VERIFIED" and not self.evidence_refs:
            raise ValueError("VERIFIED report requires evidence references")


@dataclass(frozen=True)
class LearningUpdate:
    update_id: str
    target: str
    change_summary: str
    evidence_refs: Tuple[str, ...] = ()
    status: str = "PROPOSED"

    def __post_init__(self):
        if not self.update_id.strip() or not self.target.strip():
            raise ValueError("update_id and target are required")
        if not self.change_summary.strip():
            raise ValueError("change_summary is required")
        if self.status not in ("PROPOSED", "ACCEPTED", "REJECTED", "DEFERRED"):
            raise ValueError("unsupported learning update status")
        if self.status == "ACCEPTED" and not self.evidence_refs:
            raise ValueError("accepted learning updates require evidence references")

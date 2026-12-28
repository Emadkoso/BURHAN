"""BURHAN Causal Executable Intelligence package.

CEI coordinates model-independent reasoning, controlled execution, and
evidence-gated learning. Its learning ledger records proposals without
conflating execution verification with objective truth.
"""
from burhan.cei.contracts import (
    EPISTEMIC_STATUSES, ExecutionEvidence, ExperimentPlan, Hypothesis,
    KnowledgeStateUnit, LearningUpdate, Prediction, ProblemSpec,
    VerificationReport,
)
from burhan.cei.causal_model import (
    CAUSAL_STATUSES, IDENTIFICATION_STRATEGIES,
    CausalIdentification, CausalLink,
)
from burhan.cei.world_model import (
    WORLD_RELATION_TYPES, WorldEntity, WorldModelSnapshot, WorldRelation,
)
from burhan.cei.causal_review import (
    REVIEW_DECISIONS, REVIEW_DIMENSIONS, REVIEW_OUTCOMES,
    CausalReviewDecision, CausalReviewItem, evaluate_causal_review,
)
from burhan.cei.prediction_engine import (
    CalibrationReport, PredictionEvaluation, PredictionObservation,
    PredictionRegistration, build_calibration_report, evaluate_prediction,
)
from burhan.cei.experiment_design import (
    DESIGN_DECISIONS, DESIGN_DIMENSIONS, DESIGN_OUTCOMES,
    ExperimentCandidate, ExperimentDesign, ExperimentDesignReview,
    ExperimentDesignReviewItem, RankedExperiment,
    evaluate_experiment_design, rank_experiments,
)
from burhan.cei.orchestration import (
    CognitiveTaskStateMachine, InvalidTransition, TaskEvent, TaskStatus,
)
from burhan.cei.sandbox_adapter import (
    SANDBOX_ACTIONS, SandboxExecutionResult, parameters_digest,
    run_sandboxed_action,
)
from burhan.cei.execution_fabric import (
    EXECUTION_EVENT_TYPES, PREFLIGHT_DECISIONS, PREFLIGHT_DIMENSIONS,
    PREFLIGHT_OUTCOMES, VERIFICATION_STATUSES, ExecutionApproval,
    ExecutionEvent, ExecutionLedger, ExecutionPermit, ExecutionRequest,
    IndependentVerification, PreflightCheck, PreflightReview,
    append_execution_event, build_independent_verification,
    evaluate_preflight, execution_request_fingerprint, issue_execution_permit,
)
from burhan.cei.learning import (
    LEARNING_DECISIONS, UNRESOLVED_DECISIONS,
    LearningDecision, LearningFollowUpTarget, LearningLedger, LearningCycle,
    evaluate_learning_update,
)

__all__ = [
    "EPISTEMIC_STATUSES", "ExecutionEvidence", "ExperimentPlan",
    "Hypothesis", "KnowledgeStateUnit", "LearningUpdate", "Prediction",
    "ProblemSpec", "VerificationReport", "CognitiveTaskStateMachine",
    "InvalidTransition", "TaskEvent", "TaskStatus", "CAUSAL_STATUSES",
    "IDENTIFICATION_STRATEGIES", "CausalIdentification", "CausalLink",
    "WORLD_RELATION_TYPES", "WorldEntity", "WorldModelSnapshot",
    "WorldRelation", "REVIEW_DECISIONS", "REVIEW_DIMENSIONS",
    "REVIEW_OUTCOMES", "CausalReviewDecision", "CausalReviewItem",
    "evaluate_causal_review", "CalibrationReport", "PredictionEvaluation",
    "PredictionObservation", "PredictionRegistration",
    "build_calibration_report", "evaluate_prediction",
    "DESIGN_DECISIONS", "DESIGN_DIMENSIONS", "DESIGN_OUTCOMES",
    "ExperimentCandidate", "ExperimentDesign", "ExperimentDesignReview",
    "ExperimentDesignReviewItem", "RankedExperiment",
    "evaluate_experiment_design", "rank_experiments",
    "SANDBOX_ACTIONS", "SandboxExecutionResult", "parameters_digest",
    "run_sandboxed_action",
    "EXECUTION_EVENT_TYPES", "PREFLIGHT_DECISIONS", "PREFLIGHT_DIMENSIONS",
    "PREFLIGHT_OUTCOMES", "VERIFICATION_STATUSES", "ExecutionApproval",
    "ExecutionEvent", "ExecutionLedger", "ExecutionPermit", "ExecutionRequest",
    "IndependentVerification", "PreflightCheck", "PreflightReview",
    "append_execution_event", "build_independent_verification",
    "evaluate_preflight", "execution_request_fingerprint", "issue_execution_permit",
    "LEARNING_DECISIONS", "UNRESOLVED_DECISIONS", "LearningDecision",
    "LearningFollowUpTarget", "LearningLedger", "LearningCycle",
    "evaluate_learning_update",
]

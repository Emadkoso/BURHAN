"""Controlled execution protocol records for CEI.

Defines request authorization, preflight review, append-only event records and
independent-verification attestations. Contains no executor or external adapter.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import re
from typing import Tuple

PREFLIGHT_DIMENSIONS = (
    "AUTHORIZATION_SCOPE", "ACTION_BOUNDS", "REVERSIBILITY_AND_ROLLBACK",
    "DATA_HANDLING", "RISK_REVIEW", "SUCCESS_AND_STOP_CONDITIONS",
)
PREFLIGHT_OUTCOMES = ("PASS", "FAIL", "UNKNOWN")
PREFLIGHT_DECISIONS = ("READY_FOR_APPROVAL", "BLOCKED", "INSUFFICIENT_PREFLIGHT")
EXECUTION_EVENT_TYPES = ("STARTED", "SUCCEEDED", "FAILED", "CANCELLED", "BLOCKED")
VERIFICATION_STATUSES = ("VERIFIED", "REJECTED", "INCONCLUSIVE")


def _required_text(name, value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(name + " must be a non-empty string")


def _utc_timestamp(name, value):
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


def _unique_refs(name, values, allow_empty=False):
    if not isinstance(values, tuple):
        raise TypeError(name + " must be a tuple")
    if not allow_empty and not values:
        raise ValueError(name + " must not be empty")
    if any(not isinstance(v, str) or not v.strip() for v in values):
        raise ValueError(name + " must contain non-empty strings")
    if len(values) != len(set(values)):
        raise ValueError(name + " entries must be unique")


@dataclass(frozen=True)
class ExecutionRequest:
    request_id: str
    task_id: str
    experiment_id: str
    action: str
    parameters_digest: str
    declared_effect: str
    risk_level: str
    created_at: str
    approval_required: bool = True

    def __post_init__(self):
        for name in ("request_id", "task_id", "experiment_id", "action",
                     "parameters_digest", "declared_effect"):
            _required_text(name, getattr(self, name))
        if not re.fullmatch(r"[0-9a-f]{64}", self.parameters_digest):
            raise ValueError("parameters_digest must be a lowercase SHA-256 digest")
        if self.risk_level not in ("low", "medium", "high", "critical"):
            raise ValueError("unsupported risk_level")
        _utc_timestamp("created_at", self.created_at)
        if self.approval_required is not True:
            raise ValueError("approval_required must remain True")


def execution_request_fingerprint(request):
    if not isinstance(request, ExecutionRequest):
        raise TypeError("request must be ExecutionRequest")
    payload = {
        "request_id": request.request_id, "task_id": request.task_id,
        "experiment_id": request.experiment_id, "action": request.action,
        "parameters_digest": request.parameters_digest,
        "declared_effect": request.declared_effect, "risk_level": request.risk_level,
        "created_at": request.created_at, "approval_required": request.approval_required,
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class PreflightCheck:
    dimension: str
    outcome: str
    reviewer_ref: str
    evidence_refs: Tuple[str, ...]
    rationale: str

    def __post_init__(self):
        if self.dimension not in PREFLIGHT_DIMENSIONS:
            raise ValueError("unsupported preflight dimension")
        if self.outcome not in PREFLIGHT_OUTCOMES:
            raise ValueError("unsupported preflight outcome")
        _required_text("reviewer_ref", self.reviewer_ref)
        _required_text("rationale", self.rationale)
        _unique_refs("evidence_refs", self.evidence_refs, allow_empty=True)
        if self.outcome == "PASS" and not self.evidence_refs:
            raise ValueError("PASS requires evidence references")


@dataclass(frozen=True)
class PreflightReview:
    request_ref: str
    decision: str
    missing_dimensions: Tuple[str, ...]
    failed_dimensions: Tuple[str, ...]
    unknown_dimensions: Tuple[str, ...]
    checks: Tuple[PreflightCheck, ...]
    warning: str = (
        "Preflight readiness is structural only; it is not approval, execution, "
        "safety certification, or proof that an action is appropriate."
    )


def evaluate_preflight(request, checks):
    if not isinstance(request, ExecutionRequest):
        raise TypeError("request must be ExecutionRequest")
    if not isinstance(checks, tuple) or any(not isinstance(x, PreflightCheck) for x in checks):
        raise TypeError("checks must be a tuple of PreflightCheck values")
    dimensions = tuple(x.dimension for x in checks)
    if len(dimensions) != len(set(dimensions)):
        raise ValueError("each preflight dimension may appear only once")
    by_dimension = {x.dimension: x for x in checks}
    missing = tuple(d for d in PREFLIGHT_DIMENSIONS if d not in by_dimension)
    failed = tuple(d for d in PREFLIGHT_DIMENSIONS
                   if d in by_dimension and by_dimension[d].outcome == "FAIL")
    unknown = tuple(d for d in PREFLIGHT_DIMENSIONS
                    if d in by_dimension and by_dimension[d].outcome == "UNKNOWN")
    decision = ("BLOCKED" if failed else
                "INSUFFICIENT_PREFLIGHT" if missing or unknown else
                "READY_FOR_APPROVAL")
    return PreflightReview(
        execution_request_fingerprint(request), decision,
        missing, failed, unknown, checks,
    )


@dataclass(frozen=True)
class ExecutionApproval:
    approval_id: str
    request_ref: str
    scope_digest: str
    approver_ref: str
    approved_at: str
    expires_at: str

    def __post_init__(self):
        for name in ("approval_id", "request_ref", "scope_digest", "approver_ref"):
            _required_text(name, getattr(self, name))
        if not re.fullmatch(r"[0-9a-f]{64}", self.request_ref):
            raise ValueError("request_ref must be a lowercase SHA-256 digest")
        if self.scope_digest != self.request_ref:
            raise ValueError("approval scope must exactly match request fingerprint")
        approved = _utc_timestamp("approved_at", self.approved_at)
        expires = _utc_timestamp("expires_at", self.expires_at)
        if expires <= approved:
            raise ValueError("expires_at must follow approved_at")


@dataclass(frozen=True)
class ExecutionPermit:
    request_ref: str
    approval_ref: str
    issued_at: str
    expires_at: str
    preflight_decision: str = "READY_FOR_APPROVAL"


def issue_execution_permit(request, review, approval, issued_at):
    if not isinstance(request, ExecutionRequest):
        raise TypeError("request must be ExecutionRequest")
    if not isinstance(review, PreflightReview):
        raise TypeError("review must be PreflightReview")
    if not isinstance(approval, ExecutionApproval):
        raise TypeError("approval must be ExecutionApproval")
    fingerprint = execution_request_fingerprint(request)
    if review.request_ref != fingerprint or approval.request_ref != fingerprint:
        raise ValueError("preflight and approval must reference this exact request")
    recomputed = evaluate_preflight(request, review.checks)
    if (
        review.decision != recomputed.decision
        or review.missing_dimensions != recomputed.missing_dimensions
        or review.failed_dimensions != recomputed.failed_dimensions
        or review.unknown_dimensions != recomputed.unknown_dimensions
    ):
        raise ValueError("preflight review does not match its underlying checks")
    if review.decision != "READY_FOR_APPROVAL":
        raise ValueError("preflight is not ready")
    if approval.scope_digest != fingerprint:
        raise ValueError("approval scope does not match request")
    now = _utc_timestamp("issued_at", issued_at)
    approved = _utc_timestamp("approved_at", approval.approved_at)
    expires = _utc_timestamp("expires_at", approval.expires_at)
    created = _utc_timestamp("created_at", request.created_at)
    if approved < created or now < approved:
        raise ValueError("approval and permit timestamps must follow request creation")
    if now >= expires:
        raise ValueError("approval has expired")
    return ExecutionPermit(fingerprint, approval.approval_id, issued_at, approval.expires_at)


@dataclass(frozen=True)
class ExecutionEvent:
    event_id: str
    request_ref: str
    sequence: int
    event_type: str
    occurred_at: str
    actor_ref: str
    evidence_refs: Tuple[str, ...] = ()
    output_refs: Tuple[str, ...] = ()
    error_code: str = ""

    def __post_init__(self):
        for name in ("event_id", "request_ref", "actor_ref"):
            _required_text(name, getattr(self, name))
        if not re.fullmatch(r"[0-9a-f]{64}", self.request_ref):
            raise ValueError("request_ref must be a lowercase SHA-256 digest")
        if isinstance(self.sequence, bool) or not isinstance(self.sequence, int) or self.sequence < 1:
            raise ValueError("sequence must be a positive integer")
        if self.event_type not in EXECUTION_EVENT_TYPES:
            raise ValueError("unsupported execution event type")
        _utc_timestamp("occurred_at", self.occurred_at)
        _unique_refs("evidence_refs", self.evidence_refs, allow_empty=True)
        _unique_refs("output_refs", self.output_refs, allow_empty=True)
        if self.event_type == "SUCCEEDED" and not self.output_refs:
            raise ValueError("SUCCEEDED requires output references")
        if not isinstance(self.error_code, str):
            raise TypeError("error_code must be a string")
        if self.event_type in ("FAILED", "BLOCKED") and not self.error_code.strip():
            raise ValueError("FAILED and BLOCKED events require error_code")


@dataclass(frozen=True)
class ExecutionLedger:
    events: Tuple[ExecutionEvent, ...] = ()

    def __post_init__(self):
        if not isinstance(self.events, tuple):
            raise TypeError("events must be a tuple")
        if any(not isinstance(x, ExecutionEvent) for x in self.events):
            raise TypeError("events must contain ExecutionEvent values")
        ids = tuple(x.event_id for x in self.events)
        if len(ids) != len(set(ids)):
            raise ValueError("event IDs must be unique")
        for index, event in enumerate(self.events, start=1):
            if event.sequence != index:
                raise ValueError("event sequence must be contiguous and start at 1")
            if index > 1 and event.request_ref != self.events[0].request_ref:
                raise ValueError("one ledger may contain only one request")
            if index == 1 and event.event_type != "STARTED":
                raise ValueError("first ledger event must be STARTED")
            if index > 2:
                raise ValueError("ledger may contain only STARTED and one terminal event")
            if index == 2 and event.event_type == "STARTED":
                raise ValueError("second ledger event must be terminal")
            if index == 2 and _utc_timestamp(
                "event.occurred_at", event.occurred_at
            ) < _utc_timestamp("previous.occurred_at", self.events[0].occurred_at):
                raise ValueError("event timestamps must be monotonic")


def append_execution_event(ledger, event, permit=None):
    if not isinstance(ledger, ExecutionLedger) or not isinstance(event, ExecutionEvent):
        raise TypeError("ledger and event must use their CEI contract types")
    if event.sequence != len(ledger.events) + 1:
        raise ValueError("event sequence does not match next ledger position")
    if ledger.events and event.request_ref != ledger.events[0].request_ref:
        raise ValueError("event request does not match ledger request")
    if any(x.event_id == event.event_id for x in ledger.events):
        raise ValueError("event_id already exists")
    if not ledger.events:
        if event.event_type != "STARTED":
            raise ValueError("first event must be STARTED")
        if not isinstance(permit, ExecutionPermit):
            raise ValueError("STARTED requires an execution permit")
        if permit.request_ref != event.request_ref:
            raise ValueError("permit does not authorize this request")
        issued = _utc_timestamp("permit.issued_at", permit.issued_at)
        expires = _utc_timestamp("permit.expires_at", permit.expires_at)
        occurred = _utc_timestamp("event.occurred_at", event.occurred_at)
        if occurred < issued or occurred >= expires:
            raise ValueError("STARTED must occur within permit validity window")
    else:
        previous = ledger.events[-1]
        if previous.event_type != "STARTED":
            raise ValueError("execution ledger already has a terminal event")
        if event.event_type == "STARTED":
            raise ValueError("execution may start only once")
        if _utc_timestamp("event.occurred_at", event.occurred_at) < _utc_timestamp(
            "previous.occurred_at", previous.occurred_at
        ):
            raise ValueError("event timestamps must be monotonic")
    return ExecutionLedger(ledger.events + (event,))


@dataclass(frozen=True)
class IndependentVerification:
    request_ref: str
    terminal_event_ref: str
    status: str
    verifier_ref: str
    executor_ref: str
    verified_at: str
    evidence_refs: Tuple[str, ...]
    criteria_refs: Tuple[str, ...]
    limitations: Tuple[str, ...] = ()

    def __post_init__(self):
        for name in ("request_ref", "terminal_event_ref", "verifier_ref", "executor_ref"):
            _required_text(name, getattr(self, name))
        if self.status not in VERIFICATION_STATUSES:
            raise ValueError("unsupported verification status")
        _utc_timestamp("verified_at", self.verified_at)
        _unique_refs("evidence_refs", self.evidence_refs, allow_empty=True)
        _unique_refs("criteria_refs", self.criteria_refs, allow_empty=True)
        _unique_refs("limitations", self.limitations, allow_empty=True)
        if self.status == "VERIFIED" and (not self.evidence_refs or not self.criteria_refs):
            raise ValueError("VERIFIED requires evidence and criteria references")
        if self.verifier_ref == self.executor_ref:
            raise ValueError("independent verifier must differ from executor")


def build_independent_verification(
    request, ledger, verifier_ref, verified_at, evidence_refs, criteria_refs,
    status="VERIFIED", limitations=(),
):
    """Validate linkage and role separation; the verifier must inspect actual outputs."""
    if not isinstance(request, ExecutionRequest):
        raise TypeError("request must be ExecutionRequest")
    if not isinstance(ledger, ExecutionLedger) or not ledger.events:
        raise ValueError("a non-empty execution ledger is required")
    fingerprint = execution_request_fingerprint(request)
    if ledger.events[0].request_ref != fingerprint:
        raise ValueError("ledger belongs to another request")
    terminal = ledger.events[-1]
    verified_time = _utc_timestamp("verified_at", verified_at)
    terminal_time = _utc_timestamp("terminal.occurred_at", terminal.occurred_at)
    if verified_time < terminal_time:
        raise ValueError("verification must occur at or after the terminal event")
    if terminal.event_type not in ("SUCCEEDED", "FAILED", "CANCELLED", "BLOCKED"):
        raise ValueError("execution ledger has no terminal event")
    if status == "VERIFIED" and terminal.event_type != "SUCCEEDED":
        raise ValueError("only successful execution can be verified")
    if status == "VERIFIED" and not set(terminal.output_refs).issubset(set(evidence_refs)):
        raise ValueError("verification evidence must include every execution output")
    return IndependentVerification(
        fingerprint, terminal.event_id, status, verifier_ref, terminal.actor_ref,
        verified_at, evidence_refs, criteria_refs, limitations,
    )

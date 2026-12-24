"""Deterministic task lifecycle with approval and evidence-gated completion."""
from dataclasses import dataclass
from enum import Enum
from typing import Optional, Tuple

from burhan.cei.contracts.execution import VerificationReport


class TaskStatus(str, Enum):
    RECEIVED = "RECEIVED"
    UNDERSTANDING = "UNDERSTANDING"
    MODELING = "MODELING"
    REASONING = "REASONING"
    PLANNING = "PLANNING"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    EXECUTING = "EXECUTING"
    VERIFYING = "VERIFYING"
    COMPLETED = "COMPLETED"
    PARTIAL = "PARTIAL"
    FAILED = "FAILED"
    ABSTAINED = "ABSTAINED"


TERMINAL_STATUSES = frozenset((
    TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.ABSTAINED,
))

_ALLOWED = {
    TaskStatus.RECEIVED: {TaskStatus.UNDERSTANDING, TaskStatus.FAILED},
    TaskStatus.UNDERSTANDING: {
        TaskStatus.MODELING, TaskStatus.ABSTAINED, TaskStatus.FAILED
    },
    TaskStatus.MODELING: {
        TaskStatus.REASONING, TaskStatus.PLANNING,
        TaskStatus.ABSTAINED, TaskStatus.FAILED
    },
    TaskStatus.REASONING: {
        TaskStatus.MODELING, TaskStatus.PLANNING,
        TaskStatus.ABSTAINED, TaskStatus.FAILED
    },
    TaskStatus.PLANNING: {
        TaskStatus.AWAITING_APPROVAL, TaskStatus.EXECUTING,
        TaskStatus.VERIFYING, TaskStatus.ABSTAINED, TaskStatus.FAILED
    },
    TaskStatus.AWAITING_APPROVAL: {
        TaskStatus.EXECUTING, TaskStatus.PLANNING,
        TaskStatus.ABSTAINED, TaskStatus.FAILED
    },
    TaskStatus.EXECUTING: {
        TaskStatus.VERIFYING, TaskStatus.PARTIAL, TaskStatus.FAILED
    },
    TaskStatus.VERIFYING: {
        TaskStatus.COMPLETED, TaskStatus.PARTIAL, TaskStatus.FAILED,
        TaskStatus.PLANNING, TaskStatus.REASONING, TaskStatus.ABSTAINED
    },
    TaskStatus.PARTIAL: {
        TaskStatus.PLANNING, TaskStatus.VERIFYING, TaskStatus.ABSTAINED
    },
}


@dataclass(frozen=True)
class TaskEvent:
    sequence: int
    previous: TaskStatus
    current: TaskStatus
    reason: str
    approval_ref: Optional[str] = None
    verification_ref: Optional[str] = None


class InvalidTransition(ValueError):
    """Raised when a task lifecycle transition violates the state contract."""


class CognitiveTaskStateMachine:
    def __init__(self, task_id: str, approval_required: bool = True):
        if not task_id or not task_id.strip():
            raise ValueError("task_id is required")
        if not isinstance(approval_required, bool):
            raise TypeError("approval_required must be bool")
        self.task_id = task_id
        self.approval_required = approval_required
        self._status = TaskStatus.RECEIVED
        self._events = []

    @property
    def status(self) -> TaskStatus:
        return self._status

    @property
    def events(self) -> Tuple[TaskEvent, ...]:
        return tuple(self._events)

    def transition(
        self,
        target: TaskStatus,
        reason: str,
        verification: Optional[VerificationReport] = None,
        approval_ref: Optional[str] = None,
    ) -> TaskEvent:
        if not isinstance(target, TaskStatus):
            raise TypeError("target must be a TaskStatus")
        if not reason or not reason.strip():
            raise ValueError("transition reason is required")
        if self._status in TERMINAL_STATUSES:
            raise InvalidTransition("terminal tasks cannot transition")
        if target not in _ALLOWED.get(self._status, set()):
            raise InvalidTransition(
                "transition not allowed: {} -> {}".format(
                    self._status.value, target.value
                )
            )
        if (
            self._status == TaskStatus.PLANNING
            and target == TaskStatus.EXECUTING
            and self.approval_required
        ):
            raise InvalidTransition(
                "approval-required tasks must pass through AWAITING_APPROVAL"
            )
        if self._status == TaskStatus.AWAITING_APPROVAL and target == TaskStatus.EXECUTING:
            if not approval_ref or not approval_ref.strip():
                raise InvalidTransition(
                    "execution after approval requires an approval reference"
                )
        if target == TaskStatus.COMPLETED:
            if verification is None:
                raise InvalidTransition("COMPLETED requires a verification report")
            if verification.task_id != self.task_id:
                raise InvalidTransition("verification report belongs to another task")
            if verification.status != "VERIFIED" or not verification.success_criteria_met:
                raise InvalidTransition(
                    "COMPLETED requires verified success criteria"
                )
        event = TaskEvent(
            sequence=len(self._events) + 1,
            previous=self._status,
            current=target,
            reason=reason,
            approval_ref=approval_ref,
            verification_ref=(
                verification.evidence_refs[0]
                if target == TaskStatus.COMPLETED and verification is not None
                else None
            ),
        )
        self._events.append(event)
        self._status = target
        return event

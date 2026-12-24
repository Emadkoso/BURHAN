"""State transition and evidence-gated completion tests."""
import unittest

from burhan.cei import (
    CognitiveTaskStateMachine, InvalidTransition, TaskStatus,
    VerificationReport,
)


class StateMachineTests(unittest.TestCase):
    def _to_planning(self, machine):
        machine.transition(TaskStatus.UNDERSTANDING, "intent parsed")
        machine.transition(TaskStatus.MODELING, "problem represented")
        machine.transition(TaskStatus.REASONING, "hypotheses reviewed")
        machine.transition(TaskStatus.PLANNING, "strategy selected")

    def test_valid_progression(self):
        machine = CognitiveTaskStateMachine("task-1")
        self._to_planning(machine)
        machine.transition(TaskStatus.AWAITING_APPROVAL, "external action needs consent")
        machine.transition(
            TaskStatus.EXECUTING, "approval received", approval_ref="approval:task-1"
        )
        machine.transition(TaskStatus.VERIFYING, "execution evidence captured")
        report = VerificationReport(
            task_id="task-1", status="VERIFIED",
            success_criteria_met=True, evidence_refs=("test-run:42",),
        )
        machine.transition(TaskStatus.COMPLETED, "acceptance criteria passed", report)
        self.assertEqual(machine.status, TaskStatus.COMPLETED)
        self.assertEqual(len(machine.events), 8)

    def test_completion_without_verification_is_rejected(self):
        machine = CognitiveTaskStateMachine("task-2", approval_required=False)
        self._to_planning(machine)
        machine.transition(TaskStatus.VERIFYING, "no external action required")
        with self.assertRaises(InvalidTransition):
            machine.transition(TaskStatus.COMPLETED, "model says done")

    def test_wrong_task_verification_is_rejected(self):
        machine = CognitiveTaskStateMachine("task-3", approval_required=False)
        self._to_planning(machine)
        machine.transition(TaskStatus.VERIFYING, "checks finished")
        report = VerificationReport(
            task_id="other-task", status="VERIFIED",
            success_criteria_met=True, evidence_refs=("proof:1",),
        )
        with self.assertRaises(InvalidTransition):
            machine.transition(TaskStatus.COMPLETED, "wrong evidence", report)

    def test_terminal_state_cannot_be_reopened(self):
        machine = CognitiveTaskStateMachine("task-4")
        machine.transition(TaskStatus.FAILED, "input unavailable")
        with self.assertRaises(InvalidTransition):
            machine.transition(TaskStatus.UNDERSTANDING, "retry")

    def test_event_history_is_immutable_to_callers(self):
        machine = CognitiveTaskStateMachine("task-5")
        machine.transition(TaskStatus.UNDERSTANDING, "parsed")
        history = machine.events
        self.assertIsInstance(history, tuple)
        self.assertEqual(history[0].sequence, 1)

    def test_approval_gate_cannot_be_bypassed(self):
        machine = CognitiveTaskStateMachine("task-6")
        self._to_planning(machine)
        with self.assertRaises(InvalidTransition):
            machine.transition(TaskStatus.EXECUTING, "skip consent")

    def test_approval_reference_is_required(self):
        machine = CognitiveTaskStateMachine("task-7")
        self._to_planning(machine)
        machine.transition(TaskStatus.AWAITING_APPROVAL, "external action")
        with self.assertRaises(InvalidTransition):
            machine.transition(TaskStatus.EXECUTING, "approval received")
        machine.transition(
            TaskStatus.EXECUTING, "approval received", approval_ref="approval:7"
        )
        self.assertEqual(machine.status, TaskStatus.EXECUTING)


if __name__ == "__main__":
    unittest.main()

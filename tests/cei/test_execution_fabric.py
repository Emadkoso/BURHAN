"""Standard-library tests for CEI Phase 5 controlled execution contracts."""
import hashlib
import unittest
from dataclasses import replace

from burhan.cei import (
    ExecutionApproval, ExecutionEvent, ExecutionLedger, ExecutionRequest,
    IndependentVerification, PREFLIGHT_DIMENSIONS, PreflightCheck,
    append_execution_event, build_independent_verification,
    evaluate_preflight, execution_request_fingerprint, issue_execution_permit,
)


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def request():
    return ExecutionRequest(
        "req-1", "task-1", "exp-1", "bounded-local-check",
        digest("fixed-inputs"), "read-only validation", "low",
        "2026-12-24T10:00:00Z",
    )


def checks(outcome="PASS"):
    return tuple(PreflightCheck(
        dimension, outcome, "reviewer:" + dimension,
        ("preflight:" + dimension,) if outcome == "PASS" else (),
        "reviewed",
    ) for dimension in PREFLIGHT_DIMENSIONS)


def permit_for(item):
    review = evaluate_preflight(item, checks())
    fingerprint = execution_request_fingerprint(item)
    approval = ExecutionApproval(
        "approval-1", fingerprint, fingerprint, "human-approver",
        "2026-12-24T10:01:00Z", "2026-12-24T10:10:00Z",
    )
    return issue_execution_permit(item, review, approval, "2026-12-24T10:02:00Z")


def started_ledger(item):
    fingerprint = execution_request_fingerprint(item)
    return append_execution_event(
        ExecutionLedger(),
        ExecutionEvent(
            "event-1", fingerprint, 1, "STARTED",
            "2026-12-24T10:03:00Z", "executor-1",
        ),
        permit_for(item),
    )


class ControlledExecutionFabricTests(unittest.TestCase):
    def test_request_requires_sha256_and_mandatory_approval(self):
        with self.assertRaises(ValueError):
            ExecutionRequest("r", "t", "e", "a", "bad", "effect", "low",
                             "2026-12-24T10:00:00Z")
        self.assertIs(request().approval_required, True)

    def test_incomplete_preflight_is_not_ready(self):
        result = evaluate_preflight(request(), checks()[:-1])
        self.assertEqual(result.decision, "INSUFFICIENT_PREFLIGHT")
        self.assertEqual(result.missing_dimensions, (PREFLIGHT_DIMENSIONS[-1],))

    def test_failed_preflight_blocks(self):
        values = list(checks())
        values[0] = PreflightCheck(PREFLIGHT_DIMENSIONS[0], "FAIL", "reviewer",
                                   (), "scope failed")
        self.assertEqual(evaluate_preflight(request(), tuple(values)).decision, "BLOCKED")

    def test_unknown_preflight_is_not_ready(self):
        values = list(checks())
        values[0] = PreflightCheck(PREFLIGHT_DIMENSIONS[0], "UNKNOWN", "reviewer",
                                   (), "unknown")
        self.assertEqual(
            evaluate_preflight(request(), tuple(values)).decision,
            "INSUFFICIENT_PREFLIGHT",
        )

    def test_duplicate_preflight_dimension_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_preflight(request(), checks() + (checks()[0],))

    def test_pass_requires_evidence(self):
        with self.assertRaises(ValueError):
            PreflightCheck(PREFLIGHT_DIMENSIONS[0], "PASS", "reviewer", (), "checked")

    def test_approval_must_match_exact_request(self):
        item = request()
        review = evaluate_preflight(item, checks())
        wrong = digest("other")
        approval = ExecutionApproval("a", wrong, wrong, "approver",
                                     "2026-12-24T10:01:00Z",
                                     "2026-12-24T10:10:00Z")
        with self.assertRaises(ValueError):
            issue_execution_permit(item, review, approval, "2026-12-24T10:02:00Z")

    def test_expired_approval_rejected(self):
        item = request()
        review = evaluate_preflight(item, checks())
        fingerprint = execution_request_fingerprint(item)
        approval = ExecutionApproval("a", fingerprint, fingerprint, "approver",
                                     "2026-12-24T10:01:00Z",
                                     "2026-12-24T10:02:00Z")
        with self.assertRaises(ValueError):
            issue_execution_permit(item, review, approval, "2026-12-24T10:02:00Z")

    def test_permit_requires_ready_preflight(self):
        item = request()
        review = evaluate_preflight(item, checks()[:-1])
        fingerprint = execution_request_fingerprint(item)
        approval = ExecutionApproval("a", fingerprint, fingerprint, "approver",
                                     "2026-12-24T10:01:00Z",
                                     "2026-12-24T10:10:00Z")
        with self.assertRaises(ValueError):
            issue_execution_permit(item, review, approval, "2026-12-24T10:02:00Z")

    def test_forged_ready_decision_cannot_bypass_missing_checks(self):
        item = request()
        incomplete = evaluate_preflight(item, checks()[:-1])
        forged = replace(
            incomplete, decision="READY_FOR_APPROVAL",
            missing_dimensions=(), failed_dimensions=(), unknown_dimensions=(),
        )
        fingerprint = execution_request_fingerprint(item)
        approval = ExecutionApproval("a", fingerprint, fingerprint, "approver",
                                     "2026-12-24T10:01:00Z",
                                     "2026-12-24T10:10:00Z")
        with self.assertRaises(ValueError):
            issue_execution_permit(item, forged, approval, "2026-12-24T10:02:00Z")

    def test_start_requires_permit(self):
        item = request()
        event = ExecutionEvent("event-1", execution_request_fingerprint(item), 1,
                               "STARTED", "2026-12-24T10:03:00Z", "executor")
        with self.assertRaises(ValueError):
            append_execution_event(ExecutionLedger(), event)

    def test_ledger_append_is_immutable(self):
        item = request()
        ledger = started_ledger(item)
        self.assertEqual(ExecutionLedger().events, ())
        self.assertEqual(len(ledger.events), 1)

    def test_fractional_second_start_time_is_compared_as_datetime(self):
        item = request()
        fingerprint = execution_request_fingerprint(item)
        event = ExecutionEvent(
            "event-fractional", fingerprint, 1, "STARTED",
            "2026-12-24T10:02:00.100Z", "executor-1",
        )
        ledger = append_execution_event(ExecutionLedger(), event, permit_for(item))
        self.assertEqual(len(ledger.events), 1)

    def test_second_start_rejected(self):
        item = request()
        ledger = started_ledger(item)
        event = ExecutionEvent("event-2", execution_request_fingerprint(item), 2,
                               "STARTED", "2026-12-24T10:04:00Z", "executor")
        with self.assertRaises(ValueError):
            append_execution_event(ledger, event)

    def test_success_requires_output_reference(self):
        with self.assertRaises(ValueError):
            ExecutionEvent("event-2", digest("r"), 2, "SUCCEEDED",
                           "2026-12-24T10:04:00Z", "executor")

    def test_terminal_event_closes_ledger(self):
        item = request()
        fingerprint = execution_request_fingerprint(item)
        ledger = started_ledger(item)
        ledger = append_execution_event(
            ledger, ExecutionEvent("event-2", fingerprint, 2, "SUCCEEDED",
                                   "2026-12-24T10:04:00Z", "executor",
                                   output_refs=("artifact:1",)),
        )
        with self.assertRaises(ValueError):
            append_execution_event(
                ledger, ExecutionEvent("event-3", fingerprint, 3, "FAILED",
                                       "2026-12-24T10:05:00Z", "executor",
                                       error_code="late-failure"),
            )

    def test_event_time_must_be_monotonic(self):
        item = request()
        ledger = started_ledger(item)
        event = ExecutionEvent("event-2", execution_request_fingerprint(item), 2,
                               "FAILED", "2026-12-24T10:02:30Z", "executor",
                               error_code="failed")
        with self.assertRaises(ValueError):
            append_execution_event(ledger, event)

    def test_verifier_must_differ_from_executor(self):
        item = request()
        fingerprint = execution_request_fingerprint(item)
        ledger = append_execution_event(
            started_ledger(item),
            ExecutionEvent("event-2", fingerprint, 2, "SUCCEEDED",
                           "2026-12-24T10:04:00Z", "executor-1",
                           output_refs=("artifact:1",)),
        )
        with self.assertRaises(ValueError):
            build_independent_verification(
                item, ledger, "executor-1", "2026-12-24T10:05:00Z",
                ("artifact:1",), ("criterion:1",),
            )

    def test_verification_must_cover_all_outputs(self):
        item = request()
        fingerprint = execution_request_fingerprint(item)
        ledger = append_execution_event(
            started_ledger(item),
            ExecutionEvent("event-2", fingerprint, 2, "SUCCEEDED",
                           "2026-12-24T10:04:00Z", "executor-1",
                           output_refs=("artifact:1", "artifact:2")),
        )
        with self.assertRaises(ValueError):
            build_independent_verification(
                item, ledger, "verifier", "2026-12-24T10:05:00Z",
                ("artifact:1",), ("criterion:1",),
            )

    def test_independent_verification_records_roles(self):
        item = request()
        fingerprint = execution_request_fingerprint(item)
        ledger = append_execution_event(
            started_ledger(item),
            ExecutionEvent("event-2", fingerprint, 2, "SUCCEEDED",
                           "2026-12-24T10:04:00Z", "executor-1",
                           output_refs=("artifact:1",)),
        )
        report = build_independent_verification(
            item, ledger, "verifier-1", "2026-12-24T10:05:00Z",
            ("artifact:1", "inspection:1"), ("criterion:1",),
        )
        self.assertIsInstance(report, IndependentVerification)
        self.assertEqual(report.status, "VERIFIED")
        self.assertNotEqual(report.verifier_ref, report.executor_ref)

    def test_failed_execution_cannot_be_verified(self):
        item = request()
        fingerprint = execution_request_fingerprint(item)
        ledger = append_execution_event(
            started_ledger(item),
            ExecutionEvent("event-2", fingerprint, 2, "FAILED",
                           "2026-12-24T10:04:00Z", "executor-1",
                           error_code="runtime-error"),
        )
        with self.assertRaises(ValueError):
            build_independent_verification(
                item, ledger, "verifier", "2026-12-24T10:05:00Z",
                ("log:1",), ("criterion:1",),
            )


if __name__ == "__main__":
    unittest.main()

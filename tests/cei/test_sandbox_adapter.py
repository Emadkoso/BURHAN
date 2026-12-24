"""Acceptance tests for the bounded CEI sandbox adapter."""
import hashlib
import unittest

from burhan.cei import (
    ExecutionPermit, ExecutionRequest, SANDBOX_ACTIONS,
    parameters_digest, run_sandboxed_action,
)


def request(action, parameters):
    return ExecutionRequest(
        "req-" + action, "task-1", "exp-1", action,
        parameters_digest(parameters), "pure in-process computation", "low",
        "2026-12-24T10:00:00Z",
    )


def permit(item):
    from burhan.cei import execution_request_fingerprint
    fingerprint = execution_request_fingerprint(item)
    return ExecutionPermit(
        fingerprint, "approval-1", "2026-12-24T10:01:00Z",
        "2026-12-24T10:10:00Z",
    )


class SandboxedExecutionAdapterTests(unittest.TestCase):
    def test_allowlist_is_fixed_and_bounded(self):
        self.assertEqual(
            SANDBOX_ACTIONS,
            ("text.length", "text.contains", "number.add", "number.compare"),
        )

    def test_dry_run_is_default_and_does_not_produce_output(self):
        params = {"text": "BURHAN"}
        result = run_sandboxed_action(request("text.length", params), params)
        self.assertEqual(result.status, "DRY_RUN")
        self.assertTrue(result.dry_run)
        self.assertEqual(result.output_json, "")
        self.assertEqual(result.output_ref, "")

    def test_execution_requires_permit(self):
        params = {"left": 2, "right": 3}
        with self.assertRaises(ValueError):
            run_sandboxed_action(
                request("number.add", params), params, dry_run=False,
                executed_at="2026-12-24T10:02:00Z",
            )

    def test_exact_request_permit_executes_pure_operation(self):
        params = {"left": 2, "right": 3}
        item = request("number.add", params)
        result = run_sandboxed_action(
            item, params, dry_run=False, permit=permit(item),
            executed_at="2026-12-24T10:02:00Z",
        )
        self.assertEqual(result.status, "EXECUTED")
        self.assertEqual(result.output_json, '{"value":5}')
        self.assertTrue(result.output_ref.startswith("sha256:"))

    def test_parameter_digest_mismatch_rejected(self):
        params = {"text": "original"}
        item = request("text.length", params)
        with self.assertRaises(ValueError):
            run_sandboxed_action(item, {"text": "changed"})

    def test_unlisted_action_rejected(self):
        params = {}
        item = ExecutionRequest(
            "r", "t", "e", "python.exec",
            hashlib.sha256(b"{}").hexdigest(), "arbitrary code", "low",
            "2026-12-24T10:00:00Z",
        )
        with self.assertRaises(ValueError):
            run_sandboxed_action(item, params)

    def test_wrong_permit_rejected(self):
        params = {"text": "hello"}
        item = request("text.length", params)
        other = request("text.length", {"text": "other"})
        with self.assertRaises(ValueError):
            run_sandboxed_action(
                item, params, dry_run=False, permit=permit(other),
                executed_at="2026-12-24T10:02:00Z",
            )

    def test_expired_or_early_permit_rejected(self):
        params = {"text": "hello"}
        item = request("text.length", params)
        with self.assertRaises(ValueError):
            run_sandboxed_action(
                item, params, dry_run=False, permit=permit(item),
                executed_at="2026-12-24T10:10:00Z",
            )
        with self.assertRaises(ValueError):
            run_sandboxed_action(
                item, params, dry_run=False, permit=permit(item),
                executed_at="2026-12-24T10:00:30Z",
            )

    def test_text_contains(self):
        params = {"text": "causal evidence", "substring": "evidence"}
        item = request("text.contains", params)
        result = run_sandboxed_action(
            item, params, dry_run=False, permit=permit(item),
            executed_at="2026-12-24T10:02:00Z",
        )
        self.assertEqual(result.output_json, '{"contains":true}')

    def test_number_compare(self):
        params = {"left": 2, "right": 5}
        item = request("number.compare", params)
        result = run_sandboxed_action(
            item, params, dry_run=False, permit=permit(item),
            executed_at="2026-12-24T10:02:00Z",
        )
        self.assertEqual(result.output_json, '{"ordering":"LESS"}')

    def test_boolean_is_not_accepted_as_number(self):
        params = {"left": True, "right": 1}
        item = request("number.add", params)
        with self.assertRaises(TypeError):
            run_sandboxed_action(
                item, params, dry_run=False, permit=permit(item),
                executed_at="2026-12-24T10:02:00Z",
            )

    def test_non_finite_numbers_rejected(self):
        params = {"left": float("nan"), "right": 1}
        with self.assertRaises(ValueError):
            parameters_digest(params)

    def test_exact_parameter_shapes_required(self):
        params = {"text": "abc", "extra": "not allowed"}
        item = request("text.length", params)
        with self.assertRaises(ValueError):
            run_sandboxed_action(
                item, params, dry_run=False, permit=permit(item),
                executed_at="2026-12-24T10:02:00Z",
            )


if __name__ == "__main__":
    unittest.main()

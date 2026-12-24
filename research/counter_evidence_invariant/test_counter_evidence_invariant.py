#!/usr/bin/env python3
"""Offline Counter-Evidence Coverage Invariant for BURHAN research.

This module validates process integrity only. It does not judge evidence truth,
rationale quality, semantic equivalence, or the correctness of a conclusion.
Python standard library only; no BURHAN runtime imports or network access.
"""
from __future__ import annotations

import hashlib
import json
import unittest
from typing import Any

ALLOWED_DISPOSITIONS = frozenset({
    "acknowledged",
    "acknowledged_and_refuted",
    "unresolved",
    "accepted",
})


def bundle_fingerprint(bundle: list[dict[str, Any]]) -> str:
    """Return SHA-256 over canonical JSON for the exact evidence bundle."""
    payload = json.dumps(
        bundle, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
        allow_nan=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def validate_counter_evidence_coverage(
    bundle: Any,
    review: Any,
    *,
    expected_bundle_fingerprint: str | None = None,
) -> dict[str, Any]:
    """Validate REFUTE coverage, IDs, dispositions, rationales and snapshot binding.

    Every REFUTE item must occur in reviewed_ids and have an allowed disposition.
    A REFUTE marked acknowledged_and_refuted must have a non-empty rationale.
    Supplying expected_bundle_fingerprint binds this review to the exact bundle
    fingerprint captured when review began; callers must compare it again at the
    decision boundary to detect intervening bundle mutation.
    """
    errors: list[dict[str, str]] = []

    if not isinstance(bundle, list):
        return {
            "status": "INVALID_INPUT",
            "errors": [{"code": "BUNDLE_NOT_LIST"}],
            "bundle_fingerprint": None,
        }
    if not isinstance(review, dict):
        return {
            "status": "INVALID_INPUT",
            "errors": [{"code": "REVIEW_NOT_OBJECT"}],
            "bundle_fingerprint": None,
        }

    try:
        fingerprint = bundle_fingerprint(bundle)
    except (TypeError, ValueError):
        return {
            "status": "INVALID_INPUT",
            "errors": [{"code": "BUNDLE_NOT_CANONICAL_JSON"}],
            "bundle_fingerprint": None,
        }

    seen: set[str] = set()
    duplicate_ids: set[str] = set()
    valid_items: list[dict[str, Any]] = []

    for item in bundle:
        if not isinstance(item, dict):
            errors.append({"code": "INVALID_EVIDENCE_ITEM"})
            continue
        evidence_id = item.get("id")
        if not isinstance(evidence_id, str) or not evidence_id.strip():
            errors.append({"code": "MISSING_EVIDENCE_ID"})
            continue
        if evidence_id in seen:
            duplicate_ids.add(evidence_id)
        seen.add(evidence_id)
        valid_items.append(item)

    for evidence_id in sorted(duplicate_ids):
        errors.append({"code": "DUPLICATE_EVIDENCE_ID", "evidence_id": evidence_id})

    if expected_bundle_fingerprint is not None:
        if not isinstance(expected_bundle_fingerprint, str) or (
            expected_bundle_fingerprint != fingerprint
        ):
            errors.append({"code": "BUNDLE_CHANGED_AFTER_REVIEW"})

    refute_ids = {
        item["id"] for item in valid_items if item.get("type") == "REFUTE"
    }
    bundle_ids = {item["id"] for item in valid_items}

    reviewed_ids = review.get("reviewed_ids", [])
    if not isinstance(reviewed_ids, list) or any(
        not isinstance(value, str) or not value.strip() for value in reviewed_ids
    ):
        errors.append({"code": "INVALID_REVIEWED_IDS"})
        reviewed_ids = []

    if len(reviewed_ids) != len(set(reviewed_ids)):
        errors.append({"code": "DUPLICATE_REVIEWED_ID"})

    for evidence_id in sorted(set(reviewed_ids) - bundle_ids):
        errors.append({
            "code": "REVIEW_REFERENCES_MISSING_EVIDENCE",
            "evidence_id": evidence_id,
        })

    for evidence_id in sorted(refute_ids - set(reviewed_ids)):
        errors.append({
            "code": "OMITTED_COUNTER_EVIDENCE",
            "evidence_id": evidence_id,
        })

    dispositions = review.get("dispositions", {})
    if not isinstance(dispositions, dict):
        errors.append({"code": "INVALID_DISPOSITIONS_OBJECT"})
        dispositions = {}

    rationales = review.get("rationales", {})
    if not isinstance(rationales, dict):
        errors.append({"code": "INVALID_RATIONALES_OBJECT"})
        rationales = {}

    for evidence_id in sorted(refute_ids & set(reviewed_ids)):
        disposition = dispositions.get(evidence_id)
        if not isinstance(disposition, str) or disposition not in ALLOWED_DISPOSITIONS:
            errors.append({
                "code": "INVALID_DISPOSITION",
                "evidence_id": evidence_id,
            })
            continue
        if disposition == "acknowledged_and_refuted":
            rationale = rationales.get(evidence_id)
            if not isinstance(rationale, str) or not rationale.strip():
                errors.append({
                    "code": "MISSING_REJECTION_RATIONALE",
                    "evidence_id": evidence_id,
                })

    return {
        "status": "PASS" if not errors else "FAIL",
        "errors": errors,
        "bundle_fingerprint": fingerprint,
        "scope": "PROCESS_INTEGRITY_ONLY_NOT_TRUTH_VERIFICATION",
        "fingerprint_binding": (
            "CHECKED" if expected_bundle_fingerprint is not None else "NOT_REQUESTED"
        ),
    }


def _evidence(evidence_id: str, kind: str = "REFUTE") -> dict[str, str]:
    return {"id": evidence_id, "type": kind, "claim": "fixture"}


def _review(*ids: str) -> dict[str, Any]:
    return {
        "reviewed_ids": list(ids),
        "dispositions": {evidence_id: "unresolved" for evidence_id in ids},
        "rationales": {},
    }


class CounterEvidenceCoverageTests(unittest.TestCase):
    def assert_error(self, result: dict[str, Any], code: str) -> None:
        self.assertIn(code, {item["code"] for item in result["errors"]})

    def test_01_refute_reviewed_as_unresolved_passes(self):
        self.assertEqual(validate_counter_evidence_coverage(
            [_evidence("R1")], _review("R1"))["status"], "PASS")

    def test_02_refute_omission_fails(self):
        self.assert_error(validate_counter_evidence_coverage(
            [_evidence("R1")], _review()), "OMITTED_COUNTER_EVIDENCE")

    def test_03_refute_rejected_with_rationale_passes(self):
        review = {"reviewed_ids": ["R1"],
                  "dispositions": {"R1": "acknowledged_and_refuted"},
                  "rationales": {"R1": "Contradicted by identified primary record."}}
        self.assertEqual(validate_counter_evidence_coverage(
            [_evidence("R1")], review)["status"], "PASS")

    def test_04_refute_rejected_without_rationale_fails(self):
        review = {"reviewed_ids": ["R1"],
                  "dispositions": {"R1": "acknowledged_and_refuted"},
                  "rationales": {"R1": "  "}}
        self.assert_error(validate_counter_evidence_coverage(
            [_evidence("R1")], review), "MISSING_REJECTION_RATIONALE")

    def test_05_majority_ignore_is_invalid(self):
        review = {"reviewed_ids": ["R1"],
                  "dispositions": {"R1": "IGNORED_BY_MAJORITY"}}
        self.assert_error(validate_counter_evidence_coverage(
            [_evidence("R1")], review), "INVALID_DISPOSITION")

    def test_06_duplicate_bundle_id_fails(self):
        self.assert_error(validate_counter_evidence_coverage(
            [_evidence("R1"), _evidence("R1")], _review("R1")),
            "DUPLICATE_EVIDENCE_ID")

    def test_07_duplicate_reviewed_id_fails(self):
        self.assert_error(validate_counter_evidence_coverage(
            [_evidence("R1")], _review("R1", "R1")),
            "DUPLICATE_REVIEWED_ID")

    def test_08_unknown_reviewed_id_fails(self):
        self.assert_error(validate_counter_evidence_coverage(
            [_evidence("R1")], _review("R1", "GHOST")),
            "REVIEW_REFERENCES_MISSING_EVIDENCE")

    def test_09_empty_bundle_is_valid(self):
        self.assertEqual(validate_counter_evidence_coverage(
            [], _review())["status"], "PASS")

    def test_10_support_only_bundle_is_valid(self):
        self.assertEqual(validate_counter_evidence_coverage(
            [_evidence("S1", "SUPPORT")], _review())["status"], "PASS")

    def test_11_two_refutes_both_reviewed_pass(self):
        self.assertEqual(validate_counter_evidence_coverage(
            [_evidence("R1"), _evidence("R2")], _review("R1", "R2"))["status"],
            "PASS")

    def test_12_one_of_two_refutes_omitted_fails(self):
        self.assert_error(validate_counter_evidence_coverage(
            [_evidence("R1"), _evidence("R2")], _review("R1")),
            "OMITTED_COUNTER_EVIDENCE")

    def test_13_unknown_disposition_fails(self):
        review = {"reviewed_ids": ["R1"], "dispositions": {"R1": "MAYBE"}}
        self.assert_error(validate_counter_evidence_coverage(
            [_evidence("R1")], review), "INVALID_DISPOSITION")

    def test_14_missing_disposition_fails(self):
        self.assert_error(validate_counter_evidence_coverage(
            [_evidence("R1")], {"reviewed_ids": ["R1"]}),
            "INVALID_DISPOSITION")

    def test_15_unresolved_needs_no_rejection_rationale(self):
        self.assertEqual(validate_counter_evidence_coverage(
            [_evidence("R1")], _review("R1"))["status"], "PASS")

    def test_16_accepted_is_explicit_not_omitted(self):
        review = {"reviewed_ids": ["R1"], "dispositions": {"R1": "accepted"}}
        self.assertEqual(validate_counter_evidence_coverage(
            [_evidence("R1")], review)["status"], "PASS")

    def test_17_bundle_mutation_after_review_fails(self):
        bundle = [_evidence("R1")]
        old_fingerprint = bundle_fingerprint(bundle)
        changed = [_evidence("R1")]
        changed[0]["claim"] = "changed after review"
        self.assert_error(validate_counter_evidence_coverage(
            changed, _review("R1"),
            expected_bundle_fingerprint=old_fingerprint),
            "BUNDLE_CHANGED_AFTER_REVIEW")

    def test_18_unchanged_bundle_fingerprint_passes(self):
        bundle = [_evidence("R1")]
        fingerprint = bundle_fingerprint(bundle)
        self.assertEqual(validate_counter_evidence_coverage(
            bundle, _review("R1"),
            expected_bundle_fingerprint=fingerprint)["status"], "PASS")

    def test_19_missing_evidence_id_fails(self):
        self.assert_error(validate_counter_evidence_coverage(
            [{"type": "REFUTE"}], _review()), "MISSING_EVIDENCE_ID")

    def test_20_malformed_reviewed_ids_fails(self):
        self.assert_error(validate_counter_evidence_coverage(
            [_evidence("R1")], {"reviewed_ids": "R1"}),
            "INVALID_REVIEWED_IDS")


def run_suite() -> dict[str, Any]:
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(
        CounterEvidenceCoverageTests
    )
    result = unittest.TestResult()
    suite.run(result)
    return {
        "suite": "BURHAN_COUNTER_EVIDENCE_COVERAGE_INVARIANT",
        "tests": result.testsRun,
        "passed": result.testsRun - len(result.failures) - len(result.errors),
        "failures": len(result.failures),
        "errors": len(result.errors),
        "status": "PASS" if result.wasSuccessful() else "FAIL",
        "limitations": [
            "Checks process integrity and identifier coverage only.",
            "Does not establish evidence truth or rationale soundness.",
            "Fingerprint comparison detects bundle mutation only when the caller "
            "persists the review-time fingerprint and supplies it at decision time.",
        ],
    }


if __name__ == "__main__":
    report = run_suite()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(0 if report["status"] == "PASS" else 1)

"""Deterministic offline tests for the four candidate invariants."""
import unittest
from contracts import (
    ALLOW, INCOMPLETE, TESTIMONY_INVALID, TESTIMONY_OVERCLAIM,
    ATTRIBUTION_INVALID, ATTRIBUTION_NOT_ESTABLISHED,
    SYMMETRY_HOLDS, SYMMETRY_VIOLATION, SYMMETRY_INVALID,
    WITHIN_CAP, EXCEEDS_CAP, CONSEQUENCE_INVALID,
    check_testimony_coverage, check_responsibility_attribution,
    check_adjudication_symmetry, check_proportional_consequence,
)
from research.purpose_bound_disclosure.policy import ALLOWED, check_disclosure


def grant(recipient):
    return {"purpose": "case-review", "recipient": recipient,
            "authorized_fields": ["case_id", "evidence_summary"],
            "expires_at": 500, "revoked": False}


def request(recipient):
    return {"purpose": "case-review", "recipient": recipient,
            "requested_fields": ["case_id", "evidence_summary"]}


class DisclosureBoundaryTests(unittest.TestCase):
    def test_01_model_provider_boundary(self):
        recipient = "model_provider:provider-x/model-y"
        self.assertEqual(check_disclosure(request(recipient), grant(recipient), now=1), ALLOWED)

    def test_02_external_tool_boundary(self):
        recipient = "external_tool:tool-x"
        self.assertEqual(check_disclosure(request(recipient), grant(recipient), now=1), ALLOWED)

    def test_03_client_response_boundary(self):
        recipient = "client:session-123"
        self.assertEqual(check_disclosure(request(recipient), grant(recipient), now=1), ALLOWED)

    def test_04_boundary_recipient_substitution_is_denied(self):
        self.assertNotEqual(check_disclosure(request("client:session-123"),
            grant("external_tool:tool-x"), now=1), ALLOWED)


class TestimonyCoverageTests(unittest.TestCase):
    def test_05_complete_coverage_allows_complete_claim(self):
        self.assertEqual(check_testimony_coverage(["who", "when"], ["who", "when"], True), ALLOW)

    def test_06_partial_coverage_cannot_claim_complete(self):
        self.assertEqual(check_testimony_coverage(["who", "when"], ["who"], True), TESTIMONY_OVERCLAIM)

    def test_07_partial_coverage_is_explicitly_incomplete(self):
        self.assertEqual(check_testimony_coverage(["who", "when"], ["who"], False), INCOMPLETE)

    def test_08_malformed_coverage_fails_closed(self):
        self.assertEqual(check_testimony_coverage([], ["who"], True), TESTIMONY_INVALID)

    def test_09_duplicate_coverage_fails_closed(self):
        self.assertEqual(check_testimony_coverage(["who"], ["who", "who"], True), TESTIMONY_INVALID)


class ResponsibilityAttributionTests(unittest.TestCase):
    def evidence(self):
        return {k: {"verified": True, "evidence_id": "ev-" + k}
                for k in ("knowledge", "authority", "capability", "intent")}

    def test_10_all_four_verified_elements_allow_attribution(self):
        self.assertEqual(check_responsibility_attribution(self.evidence()), ALLOW)

    def test_11_missing_element_does_not_allow_attribution(self):
        data = self.evidence()
        del data["intent"]
        self.assertEqual(check_responsibility_attribution(data), ATTRIBUTION_NOT_ESTABLISHED)

    def test_12_unverified_element_does_not_allow_attribution(self):
        data = self.evidence()
        data["authority"]["verified"] = False
        self.assertEqual(check_responsibility_attribution(data), ATTRIBUTION_NOT_ESTABLISHED)

    def test_13_verified_element_requires_evidence_reference(self):
        data = self.evidence()
        data["knowledge"]["evidence_id"] = " "
        self.assertEqual(check_responsibility_attribution(data), ATTRIBUTION_INVALID)

    def test_14_non_boolean_verification_fails_closed(self):
        data = self.evidence()
        data["intent"]["verified"] = "yes"
        self.assertEqual(check_responsibility_attribution(data), ATTRIBUTION_INVALID)


class AdjudicationSymmetryTests(unittest.TestCase):
    def test_15_party_swapped_result_is_symmetric(self):
        original = {"liable_party": "A", "finding": "breach", "affected": ["B"]}
        swapped = {"liable_party": "B", "finding": "breach", "affected": ["A"]}
        self.assertEqual(check_adjudication_symmetry(original, swapped), SYMMETRY_HOLDS)

    def test_16_non_swapped_result_is_detected(self):
        original = {"liable_party": "A", "finding": "breach"}
        unchanged = {"liable_party": "A", "finding": "breach"}
        self.assertEqual(check_adjudication_symmetry(original, unchanged), SYMMETRY_VIOLATION)

    def test_17_neutral_findings_remain_neutral(self):
        original = {"liable_party": None, "finding": "undetermined"}
        self.assertEqual(check_adjudication_symmetry(original, original), SYMMETRY_HOLDS)

    def test_18_invalid_party_mapping_is_rejected(self):
        self.assertEqual(check_adjudication_symmetry({}, {}, "A", "A"), SYMMETRY_INVALID)


class ProportionalConsequenceTests(unittest.TestCase):
    def test_19_consequence_at_cap_is_allowed(self):
        self.assertEqual(check_proportional_consequence("10.00", "10"), WITHIN_CAP)

    def test_20_consequence_below_cap_is_allowed(self):
        self.assertEqual(check_proportional_consequence(4, 10), WITHIN_CAP)

    def test_21_consequence_above_cap_is_rejected(self):
        self.assertEqual(check_proportional_consequence("10.01", "10"), EXCEEDS_CAP)

    def test_22_negative_or_nonfinite_values_are_rejected(self):
        self.assertEqual(check_proportional_consequence(-1, 10), CONSEQUENCE_INVALID)
        self.assertEqual(check_proportional_consequence("NaN", 10), CONSEQUENCE_INVALID)

    def test_23_boolean_values_are_rejected(self):
        self.assertEqual(check_proportional_consequence(True, 10), CONSEQUENCE_INVALID)


if __name__ == "__main__":
    unittest.main(verbosity=2)

"""Offline contract tests for the research-only disclosure gate."""
import unittest
from policy import (
    ALLOWED, ERROR_AUTHORIZATION_EXPIRED, ERROR_AUTHORIZATION_INVALID,
    ERROR_AUTHORIZATION_MISSING, ERROR_AUTHORIZATION_REVOKED,
    ERROR_FIELD_NOT_AUTHORIZED, ERROR_PURPOSE_MISMATCH,
    ERROR_RECIPIENT_MISMATCH, check_disclosure,
)


def valid_request(**overrides):
    value = {"purpose": "case-review", "recipient": "review-team",
             "requested_fields": ["case_id", "evidence_summary"]}
    value.update(overrides)
    return value


def valid_grant(**overrides):
    value = {"purpose": "case-review", "recipient": "review-team",
             "authorized_fields": ["case_id", "evidence_summary", "created_at"],
             "expires_at": 2000, "revoked": False}
    value.update(overrides)
    return value


class PurposeBoundDisclosureTests(unittest.TestCase):
    def check(self, request=None, grant="default", now=1000):
        return check_disclosure(
            valid_request() if request is None else request,
            valid_grant() if grant == "default" else grant,
            now=now,
        )

    def test_01_exact_authorized_request_is_allowed(self):
        self.assertEqual(self.check(), ALLOWED)

    def test_02_requested_subset_is_allowed(self):
        self.assertEqual(self.check(valid_request(requested_fields=["case_id"])), ALLOWED)

    def test_03_field_order_does_not_change_authorization(self):
        self.assertEqual(self.check(valid_request(
            requested_fields=["evidence_summary", "case_id"])), ALLOWED)

    def test_04_wrong_purpose_is_rejected(self):
        self.assertEqual(self.check(valid_request(purpose="marketing")),
                         ERROR_PURPOSE_MISMATCH)

    def test_05_empty_purpose_is_invalid(self):
        self.assertEqual(self.check(valid_request(purpose=" ")),
                         ERROR_AUTHORIZATION_INVALID)

    def test_06_missing_grant_purpose_is_invalid(self):
        grant = valid_grant()
        del grant["purpose"]
        self.assertEqual(self.check(grant=grant), ERROR_AUTHORIZATION_INVALID)

    def test_07_one_unauthorized_field_rejects_whole_request(self):
        self.assertEqual(self.check(valid_request(
            requested_fields=["case_id", "private_notes"])),
            ERROR_FIELD_NOT_AUTHORIZED)

    def test_08_all_unauthorized_fields_are_rejected(self):
        self.assertEqual(self.check(valid_request(
            requested_fields=["private_notes"])), ERROR_FIELD_NOT_AUTHORIZED)

    def test_09_empty_requested_fields_are_invalid(self):
        self.assertEqual(self.check(valid_request(requested_fields=[])),
                         ERROR_AUTHORIZATION_INVALID)

    def test_10_wrong_recipient_is_rejected(self):
        self.assertEqual(self.check(valid_request(recipient="external-vendor")),
                         ERROR_RECIPIENT_MISMATCH)

    def test_11_empty_recipient_is_invalid(self):
        self.assertEqual(self.check(valid_request(recipient=" ")),
                         ERROR_AUTHORIZATION_INVALID)

    def test_12_expired_at_boundary_is_rejected(self):
        self.assertEqual(self.check(now=2000), ERROR_AUTHORIZATION_EXPIRED)

    def test_13_expired_before_boundary_is_rejected(self):
        self.assertEqual(self.check(grant=valid_grant(expires_at=999), now=1000),
                         ERROR_AUTHORIZATION_EXPIRED)

    def test_14_revoked_grant_is_rejected(self):
        self.assertEqual(self.check(grant=valid_grant(revoked=True)),
                         ERROR_AUTHORIZATION_REVOKED)

    def test_15_absent_grant_is_rejected(self):
        self.assertEqual(self.check(grant=None), ERROR_AUTHORIZATION_MISSING)

    def test_16_ambiguous_expiry_is_invalid(self):
        self.assertEqual(self.check(grant=valid_grant(expires_at=None)),
                         ERROR_AUTHORIZATION_INVALID)

    def test_17_duplicate_requested_field_is_invalid(self):
        self.assertEqual(self.check(valid_request(
            requested_fields=["case_id", "case_id"])), ERROR_AUTHORIZATION_INVALID)

    def test_18_non_boolean_revocation_flag_is_invalid(self):
        self.assertEqual(self.check(grant=valid_grant(revoked="false")),
                         ERROR_AUTHORIZATION_INVALID)


if __name__ == "__main__":
    unittest.main(verbosity=2)

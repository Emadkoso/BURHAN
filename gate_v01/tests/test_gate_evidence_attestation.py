"""Adversarial acceptance tests for the signed evidence-registry GATE boundary."""
import unittest

from burhan_warrant.evidence_attestation import (
    HMACEvidenceRegistryVerifier,
    sign_evidence_registry_record,
)
from burhan.kae_evidence_kernel import KnowledgeAccountabilityKernel, Polarity
from gate_v01.gate import EnforcementGate
from gate_v01.policy import DecisionBlockedError, GatePolicy
from udt_v01.hash_chain import TraceLog


ISSUER_KEY = "offline-test-only-secret"


def _request():
    span = "Source passage authenticated by the test issuer."
    record = sign_evidence_registry_record(
        {
            "evidence_id": "EV-TRUSTED-1",
            "premise_id": "P-1",
            "source_id": "SRC-1",
            "evidence_span": span,
            "verified": True,
            "scope": ["production"],
            "polarity": "support",
            "source_authenticated": True,
            "content_verified": True,
        },
        issuer_key_id="issuer-test",
        signing_key=ISSUER_KEY,
    )
    return {
        "schema_version": "warrant.v1",
        "request_id": "REQ-EVIDENCE-1",
        "upstream_truth_status": "OK",
        "premises": [
            {
                "premise_id": "P-1",
                "source_id": "SRC-1",
                "evidence_span": span,
                "verified": True,
                "supports_relation": "predictive",
                "scope": "production",
                "link_status": "explicit",
            }
        ],
        "decision": {
            "target_relation": "predictive",
            "target_scope": "production",
            "error_cost": 0.2,
            "assumptions": [],
        },
        "evidence_registry": [record],
        "available_tests": [],
    }


def _verifier(*, revoked=()):
    return HMACEvidenceRegistryVerifier(
        {"issuer-test": ISSUER_KEY},
        revoked_evidence_ids=revoked,
    )


class TestGateSignedEvidenceRegistry(unittest.TestCase):
    def test_stage1_verified_true_with_empty_registry_is_hard_blocked(self):
        request = _request()
        request["evidence_registry"] = []
        executed = []
        log = TraceLog()
        gate = EnforcementGate(GatePolicy(mode="enforce"), evidence_verifier=_verifier())

        with self.assertRaises(DecisionBlockedError) as caught:
            gate.guard(
                lambda: executed.append("EXECUTED"),
                log,
                decision_id="D-FORGED-EMPTY",
                warrant_request=request,
            )

        self.assertEqual(executed, [])
        self.assertEqual(caught.exception.decision.outcome, "BLOCK")
        self.assertIn("EVIDENCE_REGISTRY_ATTESTATION_FAILED", caught.exception.decision.reasons)
        evidence_event = next(e for e in log.events if e.stage == "EVIDENCE_REGISTRY_CHECK")
        self.assertEqual(evidence_event.payload["status"], "INVALID")
        self.assertIn("EVIDENCE_RECORD_MISSING_OR_AMBIGUOUS:P-1", evidence_event.payload["reasons"])

    def test_valid_signed_registry_allows_matching_premise(self):
        log = TraceLog()
        gate = EnforcementGate(GatePolicy(mode="enforce"), evidence_verifier=_verifier())
        result, decision = gate.guard(
            lambda: "executed",
            log,
            decision_id="D-VALID-SIGNED",
            warrant_request=_request(),
        )
        self.assertEqual(result, "executed")
        self.assertEqual(decision.outcome, "ALLOW")
        self.assertTrue(decision.allowed)
        evidence_event = next(e for e in log.events if e.stage == "EVIDENCE_REGISTRY_CHECK")
        self.assertEqual(evidence_event.payload["status"], "VALID")
        self.assertEqual(evidence_event.payload["verified_evidence_ids"], ["EV-TRUSTED-1"])

    def test_forged_signature_is_blocked(self):
        request = _request()
        request["evidence_registry"][0]["signature"] = "0" * 64
        gate = EnforcementGate(GatePolicy(mode="enforce"), evidence_verifier=_verifier())
        with self.assertRaises(DecisionBlockedError) as caught:
            gate.guard(lambda: self.fail("forged evidence must not execute"), TraceLog(),
                       decision_id="D-FORGED-SIG", warrant_request=request)
        self.assertIn("EVIDENCE_REGISTRY_ATTESTATION_FAILED", caught.exception.decision.reasons)

    def test_tampered_evidence_span_is_blocked(self):
        request = _request()
        request["evidence_registry"][0]["evidence_span"] = "Changed after issuer signing."
        gate = EnforcementGate(GatePolicy(mode="enforce"), evidence_verifier=_verifier())
        with self.assertRaises(DecisionBlockedError):
            gate.guard(lambda: self.fail("tampered evidence must not execute"), TraceLog(),
                       decision_id="D-TAMPERED-SPAN", warrant_request=request)

    def test_revoked_evidence_is_blocked(self):
        gate = EnforcementGate(
            GatePolicy(mode="enforce"),
            evidence_verifier=_verifier(revoked=("EV-TRUSTED-1",)),
        )
        with self.assertRaises(DecisionBlockedError) as caught:
            gate.guard(lambda: self.fail("revoked evidence must not execute"), TraceLog(),
                       decision_id="D-REVOKED", warrant_request=_request())
        self.assertIn("EVIDENCE_REGISTRY_ATTESTATION_FAILED", caught.exception.decision.reasons)

    def test_missing_verifier_fails_closed(self):
        gate = EnforcementGate(GatePolicy(mode="enforce"))
        with self.assertRaises(DecisionBlockedError) as caught:
            gate.guard(lambda: self.fail("unconfigured trust must not execute"), TraceLog(),
                       decision_id="D-NO-VERIFIER", warrant_request=_request())
        self.assertIn("EVIDENCE_REGISTRY_ATTESTATION_FAILED", caught.exception.decision.reasons)


    def test_gate_requires_the_signed_record_to_exist_as_active_admissible_kae_evidence(self):
        request = _request()
        kae = KnowledgeAccountabilityKernel()
        kae.add_evidence(
            "EV-TRUSTED-1", "P-1", "SRC-1",
            source_authenticated=True, content_verified=True, scope=("production",),
        )
        verifier = HMACEvidenceRegistryVerifier(
            {"issuer-test": ISSUER_KEY}, kae_kernel=kae
        )
        gate = EnforcementGate(GatePolicy(mode="enforce"), evidence_verifier=verifier)
        result, decision = gate.guard(
            lambda: "executed", TraceLog(), decision_id="D-KAE-BACKED",
            warrant_request=request,
        )
        self.assertEqual(result, "executed")
        self.assertEqual(decision.outcome, "ALLOW")

    def test_signed_record_without_corresponding_kae_entry_is_blocked(self):
        request = _request()
        verifier = HMACEvidenceRegistryVerifier(
            {"issuer-test": ISSUER_KEY}, kae_kernel=KnowledgeAccountabilityKernel()
        )
        gate = EnforcementGate(GatePolicy(mode="enforce"), evidence_verifier=verifier)
        with self.assertRaises(DecisionBlockedError) as caught:
            gate.guard(lambda: self.fail("missing KAE record must not execute"),
                       TraceLog(), decision_id="D-KAE-MISSING", warrant_request=request)
        self.assertIn("EVIDENCE_REGISTRY_ATTESTATION_FAILED", caught.exception.decision.reasons)

    def test_kae_conflict_prevents_evidence_from_authorizing_gate(self):
        request = _request()
        kae = KnowledgeAccountabilityKernel()
        kae.add_evidence(
            "EV-TRUSTED-1", "P-1", "SRC-1",
            source_authenticated=True, content_verified=True, scope=("production",),
        )
        kae.add_evidence(
            "EV-REFUTE-1", "P-1", "SRC-REFUTE", polarity=Polarity.REFUTE,
            source_authenticated=True, content_verified=True, scope=("production",),
        )
        verifier = HMACEvidenceRegistryVerifier(
            {"issuer-test": ISSUER_KEY}, kae_kernel=kae
        )
        gate = EnforcementGate(GatePolicy(mode="enforce"), evidence_verifier=verifier)
        with self.assertRaises(DecisionBlockedError) as caught:
            gate.guard(lambda: self.fail("KAE conflict must not execute"),
                       TraceLog(), decision_id="D-KAE-CONFLICT", warrant_request=request)
        self.assertIn("EVIDENCE_REGISTRY_ATTESTATION_FAILED", caught.exception.decision.reasons)

    def test_evidence_attestation_failure_cannot_be_bypassed_in_shadow_mode(self):
        request = _request()
        request["evidence_registry"] = []
        gate = EnforcementGate(GatePolicy(mode="shadow"), evidence_verifier=_verifier())
        with self.assertRaises(DecisionBlockedError) as caught:
            gate.guard(lambda: self.fail("shadow mode must not bypass forged evidence"), TraceLog(),
                       decision_id="D-SHADOW-FORGED", warrant_request=request)
        self.assertEqual(caught.exception.decision.outcome, "BLOCK")
        self.assertFalse(caught.exception.decision.allowed)


if __name__ == "__main__":
    unittest.main(verbosity=2)

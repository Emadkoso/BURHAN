"""HTTP end-to-end tests for the zero-dependency refund policy service."""
from __future__ import annotations

import json
import os
import secrets
import sys
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from burhan_warrant.evidence_attestation import (
    HMACEvidenceRegistryVerifier, sign_evidence_registry_record,
)
from policy_gate.engine import RefundPolicyEngine
from policy_gate.server import create_server
from policy_gate.store import ReceiptStore


ISSUER = "local-test-issuer"
KEY = secrets.token_hex(32)
RECEIPT_SECRET = secrets.token_hex(32)


def sample_request(request_id: str = "refund-test-001") -> dict:
    binding = {"request_type": "refund", "transaction_id": "order-1001", "policy_id": "merchant-returns-v1"}
    record = sign_evidence_registry_record(
        {
            "evidence_id": "evidence-1",
            "premise_id": "premise-1",
            "source_id": "merchant-policy",
            "evidence_span": "Refund permitted within the documented return window.",
            "verified": True,
            "context_binding": binding,
        },
        issuer_key_id=ISSUER,
        signing_key=KEY,
    )
    return {
        "request_id": request_id,
        "policy_version": "refund-policy.v1",
        "case": dict(binding, requested_amount_minor=2500, currency="USD"),
        "warrant_request": {
            "schema_version": "warrant.v1",
            "request_id": request_id,
            "upstream_truth_status": "OK",
            "premises": [{
                "premise_id": "premise-1",
                "source_id": "merchant-policy",
                "verified": True,
                "supports_relation": "descriptive",
                "scope": "policy_guidance",
                "link_status": "explicit",
                "evidence_span": "Refund permitted within the documented return window.",
            }],
            "decision": {
                "target_relation": "descriptive",
                "target_scope": "policy_guidance",
                "error_cost": 0.2,
                "assumptions": [],
            },
            "evidence_registry": [record],
            "available_tests": [],
        },
        "ebi_transition": {
            "transition_id": request_id + "-transition",
            "boundary_level": "claim",
            "input_claims": [{
                "claim_id": "input-claim",
                "statement": "The signed policy evidence states the return window.",
                "epistemic_role": "supported_claim",
                "inferential_mode": "descriptive",
                "scope": "policy_guidance",
                "epistemic_state": "known_claim",
                "uncertainty_level": "certain",
                "conflict_state": "none",
                "evidence_refs": ["evidence-1"],
                "declared_as_fact": True,
                "verified": True,
            }],
            "output_claim": {
                "claim_id": "refund-eligibility",
                "statement": "The supplied evidence supports the requested policy check.",
                "epistemic_role": "supported_claim",
                "inferential_mode": "descriptive",
                "scope": "policy_guidance",
                "epistemic_state": "known_claim",
                "uncertainty_level": "certain",
                "conflict_state": "none",
                "evidence_refs": ["evidence-1"],
                "declared_as_fact": True,
                "verified": True,
            },
        },
    }


class PolicyGateHTTPTests(unittest.TestCase):
    def setUp(self) -> None:
        os.environ["BURHAN_ATTESTATION_SECRET"] = RECEIPT_SECRET
        os.environ["BURHAN_EVIDENCE_ISSUER_KEYS_JSON"] = json.dumps({ISSUER: KEY})
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.temp.name) / "receipts.sqlite3")
        verifier = HMACEvidenceRegistryVerifier({ISSUER: KEY})
        self.engine = RefundPolicyEngine(verifier)
        self.store = ReceiptStore(self.db_path, RECEIPT_SECRET.encode("utf-8"))
        self.server = create_server("127.0.0.1", 0, engine=self.engine, store=self.store)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = "http://127.0.0.1:%s" % self.server.server_address[1]

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.temp.cleanup()

    def get_json(self, path: str, expected: int = 200) -> dict:
        try:
            with urlopen(self.base + path, timeout=5) as response:
                self.assertEqual(response.status, expected)
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            try:
                self.assertEqual(exc.code, expected)
                return json.loads(exc.read().decode("utf-8"))
            finally:
                exc.close()

    def post_json(self, body: dict, expected: int = 200, headers: dict | None = None) -> dict:
        request_headers = {"Content-Type": "application/json"}
        if headers:
            request_headers.update(headers)
        request = Request(
            self.base + "/decide",
            data=json.dumps(body).encode("utf-8"),
            headers=request_headers,
            method="POST",
        )
        try:
            with urlopen(request, timeout=5) as response:
                self.assertEqual(response.status, expected)
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            try:
                self.assertEqual(exc.code, expected)
                return json.loads(exc.read().decode("utf-8"))
            finally:
                exc.close()

    def test_root_serves_complete_demo_guide_without_secret_leaks(self) -> None:
        with urlopen(self.base + "/", timeout=5) as response:
            self.assertEqual(response.status, 200)
            self.assertIn("text/html", response.headers.get("Content-Type", ""))
            html = response.read()
        for section in (
            b"Evidence &amp; Decision Gate for High-Stakes AI",
            b"How It Works",
            b"Supported Policy Packs",
            b"Download &amp; Run Locally",
            b"Integrate via API",
            b"Honest Boundaries &amp; Safety Notice",
            b"legal_compliance",
            b"medical_research",
            b"BURHAN_ATTESTATION_SECRET",
            b"BURHAN_EVIDENCE_ISSUER_KEYS_JSON",
            b"HMAC-SHA256",
            b"UDT tail-truncation caveat",
        ):
            self.assertIn(section, html)
        self.assertNotIn(RECEIPT_SECRET.encode("utf-8"), html)
        self.assertNotIn(KEY.encode("utf-8"), html)

    def post_demo(self, scenario: str, domain: str = "refunds") -> dict:
        request = Request(
            self.base + "/demo/run",
            data=json.dumps({"domain": domain, "scenario": scenario}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=5) as response:
            self.assertEqual(response.status, 200)
            return json.loads(response.read().decode("utf-8"))

    def test_demo_allow_conflict_and_tampered_receipts_without_secret_leak(self) -> None:
        for scenario, expected_gate, expected_invoked in (
            ("allow", "ALLOW", True),
            ("conflict", None, False),
            ("tampered", "BLOCK", True),
        ):
            receipt = self.post_demo(scenario)
            self.assertTrue(receipt["receipt_id"])
            self.assertEqual(receipt["replay_status"], "VERIFIED")
            if scenario == "allow":
                self.assertEqual(receipt["decision"], "ALLOW")
            else:
                self.assertEqual(receipt["decision"], "BLOCK")
            self.assertEqual(receipt["gate_outcome"], expected_gate)
            self.assertEqual(receipt["gate_invoked"], expected_invoked)
            encoded = json.dumps(receipt)
            self.assertNotIn(RECEIPT_SECRET, encoded)
            self.assertNotIn(KEY, encoded)
            stored = self.get_json("/receipt/" + receipt["receipt_id"])
            self.assertTrue(stored["integrity_valid"])

    def test_health(self) -> None:
        body = self.get_json("/health")
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["version"], "0.1.0")
        self.assertEqual(body["storage"], "wal-ready")

    def test_allow_valid_evidence_and_attestation(self) -> None:
        body = self.post_json(sample_request())
        self.assertEqual(body["decision"], "ALLOW")
        self.assertEqual(body["gate_outcome"], "ALLOW")
        self.assertTrue(body["attestation_valid"])
        self.assertEqual(body["replay_status"], "VERIFIED")
        self.assertEqual(body["warrant_verdict"], "JUSTIFIED")
        self.assertEqual(body["ebi_decision_verdict"], "PERMITTED")

    def test_conflict_short_circuits_before_gate(self) -> None:
        request = sample_request("refund-conflict")
        request["warrant_request"]["upstream_truth_status"] = "CONTESTED"
        request["ebi_transition"]["input_claims"][0]["conflict_state"] = "contested"
        request["ebi_transition"]["output_claim"]["conflict_state"] = "contested"
        body = self.post_json(request)
        self.assertEqual(body["decision"], "BLOCK")
        self.assertFalse(body["gate_invoked"])
        self.assertIsNone(body["gate_outcome"])
        self.assertIn("WARRANT_UPSTREAM_CONTESTED", body["reason_codes"])
        self.assertIn("EBI_CONFLICT_STATE_CONTESTED", body["reason_codes"])
        self.assertEqual(body["replay_status"], "VERIFIED")

    def test_unknown_short_circuits_and_stays_distinct_from_conflict(self) -> None:
        request = sample_request("refund-unknown")
        request["warrant_request"]["upstream_truth_status"] = "UNKNOWN"
        request["ebi_transition"]["input_claims"][0]["epistemic_state"] = "unknown"
        request["ebi_transition"]["input_claims"][0]["uncertainty_level"] = "not_applicable"
        request["ebi_transition"]["output_claim"]["epistemic_state"] = "unknown"
        request["ebi_transition"]["output_claim"]["uncertainty_level"] = "not_applicable"
        body = self.post_json(request)
        self.assertEqual(body["decision"], "BLOCK")
        self.assertIn("WARRANT_UPSTREAM_UNKNOWN", body["reason_codes"])
        self.assertIn("EBI_EPISTEMIC_STATE_UNKNOWN", body["reason_codes"])
        self.assertNotIn("WARRANT_UPSTREAM_CONTESTED", body["reason_codes"])
        self.assertEqual(body["warrant_upstream_truth_status"], "UNKNOWN")
        self.assertEqual(body["ebi_epistemic_state"], "unknown")

    def test_tampered_evidence_attestation_is_blocked_at_gate(self) -> None:
        request = sample_request("refund-tampered")
        request["warrant_request"]["evidence_registry"][0]["signature"] = "0" * 64
        body = self.post_json(request)
        self.assertEqual(body["decision"], "BLOCK")
        self.assertEqual(body["gate_outcome"], "BLOCK")
        self.assertFalse(body["attestation_valid"])
        self.assertTrue(body["gate_invoked"])
        self.assertEqual(body["gate_outcome"], "BLOCK")
        self.assertIn("EVIDENCE_REGISTRY_ATTESTATION_FAILED", body["reason_codes"])

    def test_missing_evidence_attestation_is_blocked_at_gate(self) -> None:
        request = sample_request("refund-missing-attestation")
        del request["warrant_request"]["evidence_registry"][0]["signature"]
        body = self.post_json(request)
        self.assertEqual(body["decision"], "BLOCK")
        self.assertTrue(body["gate_invoked"])
        self.assertFalse(body["attestation_valid"])
        self.assertIn("EVIDENCE_REGISTRY_ATTESTATION_FAILED", body["reason_codes"])

    def test_receipt_hit_and_404_miss(self) -> None:
        created = self.post_json(sample_request("refund-receipt"))
        receipt_id = created["receipt_id"]
        stored = self.get_json("/receipt/" + receipt_id)
        self.assertTrue(stored["integrity_valid"])
        self.assertEqual(stored["receipt_id"], receipt_id)
        missing = self.get_json("/receipt/not-a-real-receipt", expected=404)
        self.assertEqual(missing["error"], "receipt_not_found")

    def test_concurrent_decisions_persist_unique_signed_receipts(self) -> None:
        request_ids = ["refund-concurrent-%02d" % index for index in range(10)]
        requests = [sample_request(request_id) for request_id in request_ids]
        with ThreadPoolExecutor(max_workers=10) as pool:
            receipts = list(pool.map(self.post_json, requests))

        receipt_ids = [receipt["receipt_id"] for receipt in receipts]
        self.assertEqual(len(receipt_ids), 10)
        self.assertEqual(len(set(receipt_ids)), 10)
        for receipt in receipts:
            self.assertEqual(receipt["decision"], "ALLOW")
            self.assertTrue(receipt["hmac_sig"])
            self.assertTrue(
                self.store.get(receipt["receipt_id"])["integrity_valid"]
            )

    def test_idempotency_replays_same_receipt_for_same_request(self) -> None:
        body = sample_request("refund-idempotent")
        headers = {"Idempotency-Key": "refund-attempt-001"}
        first = self.post_json(body, headers=headers)
        second = self.post_json(body, headers=headers)
        self.assertEqual(first["receipt_id"], second["receipt_id"])
        self.assertEqual(first["hmac_sig"], second["hmac_sig"])
        stored = self.get_json("/receipt/" + first["receipt_id"])
        self.assertTrue(stored["integrity_valid"])

    def test_idempotency_rejects_same_key_with_different_payload(self) -> None:
        headers = {"Idempotency-Key": "refund-attempt-002"}
        first = self.post_json(sample_request("refund-idempotent-a"), headers=headers)
        changed = sample_request("refund-idempotent-b")
        conflict = self.post_json(changed, expected=409, headers=headers)
        self.assertEqual(conflict["error"], "idempotency_key_reused_with_different_request")
        self.assertTrue(self.get_json("/receipt/" + first["receipt_id"])["integrity_valid"])

    def test_concurrent_idempotent_requests_create_one_receipt(self) -> None:
        body = sample_request("refund-idempotent-concurrent")
        headers = {"Idempotency-Key": "refund-attempt-concurrent"}
        with ThreadPoolExecutor(max_workers=8) as pool:
            receipts = list(pool.map(lambda _: self.post_json(body, headers=headers), range(8)))
        receipt_ids = {receipt["receipt_id"] for receipt in receipts}
        self.assertEqual(len(receipt_ids), 1)
        self.assertTrue(self.get_json("/receipt/" + next(iter(receipt_ids)))["integrity_valid"])

    def test_invalid_idempotency_key_is_rejected(self) -> None:
        response = self.post_json(sample_request("refund-invalid-idempotency"), expected=400,
                                  headers={"Idempotency-Key": "bad key"})
        self.assertEqual(response["error"], "invalid_idempotency_key")

    def test_deterministic_repeat_run(self) -> None:
        request = sample_request("refund-deterministic")
        first = self.post_json(request)
        second = self.post_json(request)
        self.assertEqual(first["decision"], second["decision"])
        self.assertEqual(first["reason_codes"], second["reason_codes"])

    def test_malformed_json_returns_400(self) -> None:
        request = Request(
            self.base + "/decide", data=b"{broken",
            headers={"Content-Type": "application/json"}, method="POST",
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        error = caught.exception
        try:
            self.assertEqual(error.code, 400)
            self.assertEqual(json.loads(error.read())["error"], "malformed_json")
        finally:
            error.close()

    def test_missing_required_fields_returns_400(self) -> None:
        body = self.post_json({"request_id": "missing-fields"}, expected=400)
        self.assertEqual(body["error"], "invalid_request")


    def test_domains_lists_all_versioned_packs_and_disclaimers(self) -> None:
        body = self.get_json("/domains")
        domains = {item["domain"]: item for item in body["domains"]}
        self.assertEqual(set(domains), {"refunds", "legal_compliance", "medical_research", "custom"})
        for item in domains.values():
            self.assertTrue(item["policy_version"])
            self.assertTrue(item["description"])
            self.assertEqual(item["scenario_keys"], ["allow", "conflict", "unknown", "tampered"])
            self.assertTrue(item["disclaimer"])
        self.assertIn("NOT legal advice", domains["legal_compliance"]["disclaimer"])
        self.assertIn("NOT clinical diagnosis or medical advice", domains["medical_research"]["disclaimer"])

    def test_all_demo_scenarios_across_non_refund_packs(self) -> None:
        for domain in ("refunds", "legal_compliance", "medical_research"):
            for scenario in ("allow", "conflict", "unknown", "tampered"):
                with self.subTest(domain=domain, scenario=scenario):
                    receipt = self.post_demo(scenario, domain)
                    self.assertEqual(receipt["domain"], domain)
                    self.assertTrue(receipt["policy_version"])
                    self.assertTrue(receipt["disclaimer"])
                    self.assertTrue(receipt["receipt_id"])
                    self.assertEqual(receipt["replay_status"], "VERIFIED")
                    self.assertIn(receipt["warrant_upstream_truth_status"], ("OK", "UNKNOWN", "CONTESTED"))
                    if scenario in ("conflict", "unknown"):
                        self.assertFalse(receipt["gate_invoked"])
                        self.assertEqual(receipt["decision"], "BLOCK")
                    elif scenario == "tampered":
                        self.assertTrue(receipt["gate_invoked"])
                        self.assertEqual(receipt["gate_outcome"], "BLOCK")
                        self.assertFalse(receipt["attestation_valid"])
                    else:
                        self.assertTrue(receipt["gate_invoked"])
                        self.assertEqual(receipt["decision"], "ALLOW")
                    stored = self.get_json("/receipt/" + receipt["receipt_id"])
                    self.assertEqual(stored["domain"], domain)
                    self.assertTrue(stored["integrity_valid"])


    def test_custom_demo_uses_generic_structured_pack(self) -> None:
        receipt = self.post_demo("allow", "custom")
        self.assertEqual(receipt["domain"], "custom")
        self.assertEqual(receipt["decision"], "ALLOW")
        self.assertEqual(receipt["policy_version"], "custom-policy.v1")
        self.assertTrue(receipt["integrity_valid"] if "integrity_valid" in receipt else receipt["hmac_sig"])

    def test_decide_defaults_to_refunds_domain(self) -> None:
        body = self.post_json(sample_request("refund-default-domain"))
        self.assertEqual(body["domain"], "refunds")


if __name__ == "__main__":
    unittest.main()

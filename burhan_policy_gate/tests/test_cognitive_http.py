"""HTTP integration: real base engines, host-owned KAE binding and signed receipts."""
import json
import os
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.request import Request, urlopen

from test_policy_gate import sample_request, ISSUER, KEY, RECEIPT_SECRET
from burhan.kae_evidence_kernel import KnowledgeAccountabilityKernel, Polarity
from burhan_warrant.evidence_attestation import HMACEvidenceRegistryVerifier
from policy_gate.cognitive_engine import TrustedBinding, request_digest
from policy_gate.engine import RefundPolicyEngine
from policy_gate.server import create_server
from policy_gate.store import ReceiptStore


class CognitiveHTTPTests(unittest.TestCase):
    def setUp(self):
        # Isolated test-only signing key; production configuration remains fail-closed.
        env = patch.dict(os.environ, {"BURHAN_ATTESTATION_SECRET": RECEIPT_SECRET})
        env.start()
        self.addCleanup(env.stop)
        self.temp = tempfile.TemporaryDirectory()
        self.store = ReceiptStore(self.temp.name + "/receipts.db", RECEIPT_SECRET.encode())
        self.request = sample_request()
        self.request["domain"] = "refunds"
        self.digest = request_digest(self.request)
        self.bindings = {}
        self.server = create_server("127.0.0.1", 0, store=self.store,
            engine=RefundPolicyEngine(HMACEvidenceRegistryVerifier({ISSUER: KEY})),
            trusted_binding_resolver=self.bindings.get)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = "http://127.0.0.1:%d" % self.server.server_address[1]

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.temp.cleanup()

    def post(self):
        req = Request(self.url + "/decide", data=json.dumps(self.request).encode(),
                      headers={"Content-Type": "application/json"})
        with urlopen(req, timeout=10) as response:
            return json.load(response)

    def test_missing_binding_blocks_and_receipt_is_signed(self):
        result = self.post()
        self.assertEqual(result["decision"], "BLOCK")
        self.assertEqual(result["kae_state"], "UNKNOWN")
        self.assertIn("KAE_UNKNOWN", result["reason_codes"])
        with urlopen(self.url + "/receipt/" + result["receipt_id"], timeout=5) as response:
            saved = json.load(response)
        self.assertTrue(saved["integrity_valid"])
        self.assertEqual(saved["tii_journal"], result["tii_journal"])
        self.assertEqual(saved["request_hash"], self.digest)

    def test_supported_binding_does_not_bypass_base(self):
        kernel = KnowledgeAccountabilityKernel()
        kernel.add_evidence("e", "claim", "trusted", source_authenticated=True,
                            content_verified=True, scope=["scope"])
        kernel.add_justification("j", "claim", evidence_ids=["e"], rule_id="r", scope=["scope"])
        self.bindings[self.digest] = TrustedBinding(self.digest, kernel, "claim", ("scope",))
        base = RefundPolicyEngine(HMACEvidenceRegistryVerifier({ISSUER: KEY})).decide(self.request)
        result = self.post()
        self.assertEqual(result["kae_state"], "SUPPORTED")
        self.assertEqual(result["decision"], base["decision"])
        self.assertTrue(result["tii_journal"])

    def test_modified_request_cannot_reuse_binding(self):
        self.bindings[self.digest] = TrustedBinding(self.digest, KnowledgeAccountabilityKernel(), "claim", ("scope",))
        self.request["case"]["transaction_id"] = "different"
        result = self.post()
        self.assertEqual(result["decision"], "BLOCK")
        self.assertEqual(result["kae_state"], "UNKNOWN")



    def test_conflicting_evidence_is_blocked_and_recorded(self):
        kernel = KnowledgeAccountabilityKernel()
        kernel.add_evidence("support", "claim", "source-a", source_authenticated=True,
                            content_verified=True, scope=["scope"])
        kernel.add_evidence("refute", "claim", "source-b", polarity=Polarity.REFUTE,
                            source_authenticated=True, content_verified=True, scope=["scope"])
        kernel.add_justification("js", "claim", evidence_ids=["support"],
                                 rule_id="rs", scope=["scope"])
        kernel.add_justification("jr", "claim", evidence_ids=["refute"],
                                 polarity=Polarity.REFUTE, rule_id="rr", scope=["scope"])
        self.bindings[self.digest] = TrustedBinding(self.digest, kernel, "claim", ("scope",))
        result = self.post()
        self.assertEqual(result["decision"], "BLOCK")
        self.assertEqual(result["kae_state"], "CONFLICT")
        self.assertIn("KAE_CONFLICT", result["reason_codes"])
        with urlopen(self.url + "/receipt/" + result["receipt_id"], timeout=5) as response:
            saved = json.load(response)
        self.assertTrue(saved["integrity_valid"])
        self.assertEqual(saved["kae_state"], "CONFLICT")
        self.assertEqual(saved["tii_journal"], result["tii_journal"])
        self.assertEqual(saved["request_hash"], self.digest)

    def test_client_cannot_supply_trusted_binding(self):
        self.request["trusted_binding"] = {
            "claim_id": "claim", "source_authenticated": True,
            "content_verified": True, "kae_state": "SUPPORTED",
        }
        result = self.post()
        self.assertEqual(result["decision"], "BLOCK")
        self.assertEqual(result["kae_state"], "UNKNOWN")

if __name__ == "__main__":
    unittest.main()

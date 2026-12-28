"""Tests for the experimental host-wired cognitive policy adapter."""
import unittest
from unittest.mock import Mock

from burhan.kae_evidence_kernel import KnowledgeAccountabilityKernel, Polarity
from policy_gate.cognitive_engine import CognitivePolicyEngine, TrustedBinding, request_digest


class CognitiveGateTests(unittest.TestCase):
    def setUp(self):
        self.request = {"request_id": "r1"}
        self.base = Mock()
        self.base.decide.side_effect = lambda request: {
            "decision": "ALLOW", "reason_codes": [], "request_hash": request_digest(request)}
        self.kernel = KnowledgeAccountabilityKernel()

    def binding(self):
        return TrustedBinding(request_digest(self.request), self.kernel, "claim", ("scope",))

    def test_unknown_blocks(self):
        result = CognitivePolicyEngine(self.base, lambda _: self.binding()).decide(self.request)
        self.assertEqual(result["decision"], "BLOCK")
        self.assertEqual(result["kae_state"], "UNKNOWN")
        self.assertTrue(result["tii_journal"])

    def test_missing_binding_blocks(self):
        result = CognitivePolicyEngine(self.base, lambda _: None).decide(self.request)
        self.assertEqual(result["decision"], "BLOCK")

    def test_supported_does_not_override_base_block(self):
        self.kernel.add_evidence("e", "claim", "source", source_authenticated=True,
                                 content_verified=True, scope=["scope"])
        self.kernel.add_justification("j", "claim", evidence_ids=["e"],
                                      rule_id="r", scope=["scope"])
        self.base.decide.side_effect = lambda request: {
            "decision": "BLOCK", "reason_codes": ["BASE_BLOCK"]}
        result = CognitivePolicyEngine(self.base, lambda _: self.binding()).decide(self.request)
        self.assertEqual(result["kae_state"], "SUPPORTED")
        self.assertEqual(result["decision"], "BLOCK")

    def test_conflict_blocks_even_when_base_allows(self):
        self.kernel.add_evidence("s", "claim", "source-a", source_authenticated=True,
                                 content_verified=True, scope=["scope"])
        self.kernel.add_evidence("r", "claim", "source-b", polarity=Polarity.REFUTE,
                                 source_authenticated=True, content_verified=True, scope=["scope"])
        self.kernel.add_justification("js", "claim", evidence_ids=["s"], rule_id="rs", scope=["scope"])
        self.kernel.add_justification("jr", "claim", evidence_ids=["r"], polarity=Polarity.REFUTE,
                                      rule_id="rr", scope=["scope"])
        result = CognitivePolicyEngine(self.base, lambda _: self.binding()).decide(self.request)
        self.assertEqual(result["kae_state"], "CONFLICT")
        self.assertEqual(result["decision"], "BLOCK")

    def test_unverified_evidence_blocks(self):
        self.kernel.add_evidence("e", "claim", "source", source_authenticated=False,
                                 content_verified=True, scope=["scope"])
        self.kernel.add_justification("j", "claim", evidence_ids=["e"], rule_id="r", scope=["scope"])
        result = CognitivePolicyEngine(self.base, lambda _: self.binding()).decide(self.request)
        self.assertEqual(result["kae_state"], "UNKNOWN")
        self.assertEqual(result["decision"], "BLOCK")

    def test_wrong_request_binding_blocks(self):
        binding = self.binding()
        self.request["request_id"] = "r2"
        result = CognitivePolicyEngine(self.base, lambda _: binding).decide(self.request)
        self.assertEqual(result["decision"], "BLOCK")
        self.assertEqual(result["kae_state"], "UNKNOWN")


if __name__ == "__main__":
    unittest.main()

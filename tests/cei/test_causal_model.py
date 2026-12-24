import unittest

from burhan.cei.causal_model import CausalIdentification, CausalLink


class CausalModelTests(unittest.TestCase):
    def test_proposed_claim_needs_no_causal_evidence(self):
        link = CausalLink("C1", "A", "B", "A may cause B")
        self.assertEqual(link.status, "PROPOSED")

    def test_correlation_only_cannot_be_declared_causal_support(self):
        identification = CausalIdentification(
            strategy="NONE",
            evidence_refs=("CORRELATION-1",),
            scope="observed sample",
        )
        with self.assertRaises(ValueError):
            CausalLink(
                "C1", "A", "B", "A causes B",
                status="SUPPORTED_UNDER_ASSUMPTIONS",
                identification=identification,
                supporting_evidence=("CORRELATION-1",),
            )

    def test_supported_link_requires_identification_bundle(self):
        identification = CausalIdentification(
            strategy="RANDOMIZED_EXPERIMENT",
            design_ref="DESIGN-1",
            temporal_precedence=True,
            evidence_refs=("E1",),
            assumptions=("random assignment was preserved",),
            limitations=("single-site study",),
            scope="population P during interval T",
        )
        link = CausalLink(
            "C1", "A", "B", "A changes B",
            status="SUPPORTED_UNDER_ASSUMPTIONS",
            identification=identification,
            supporting_evidence=("E1",),
        )
        self.assertEqual(link.status, "SUPPORTED_UNDER_ASSUMPTIONS")

    def test_supported_link_requires_matching_evidence(self):
        identification = CausalIdentification(
            strategy="QUASI_EXPERIMENT",
            design_ref="DESIGN-1",
            temporal_precedence=True,
            evidence_refs=("E1",),
            assumptions=("parallel trends",),
            limitations=("limited external validity",),
            scope="region R and period T",
        )
        with self.assertRaises(ValueError):
            CausalLink(
                "C1", "A", "B", "A changes B",
                status="SUPPORTED_UNDER_ASSUMPTIONS",
                identification=identification,
                supporting_evidence=("E2",),
            )

    def test_unknown_strategy_rejected(self):
        with self.assertRaises(ValueError):
            CausalIdentification(strategy="CORRELATION")


if __name__ == "__main__":
    unittest.main()

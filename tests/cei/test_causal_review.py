import unittest

from burhan.cei.causal_review import (
    REVIEW_DIMENSIONS, CausalReviewItem, evaluate_causal_review,
)


class CausalReviewTests(unittest.TestCase):
    def complete_items(self):
        return tuple(
            CausalReviewItem(
                dimension=name, outcome="ADDRESSED",
                evidence_refs=("E-" + name,), reviewer_ref="REVIEWER-1",
            )
            for name in REVIEW_DIMENSIONS
        )

    def test_complete_review_is_only_ready_for_independent_review(self):
        report = evaluate_causal_review("C1", self.complete_items())
        self.assertEqual(report.decision, "READY_FOR_INDEPENDENT_REVIEW")
        self.assertIn("does not validate assumptions", report.warning)

    def test_missing_dimensions_are_insufficient(self):
        report = evaluate_causal_review("C1", ())
        self.assertEqual(report.decision, "INSUFFICIENT_EVIDENCE")
        self.assertEqual(set(report.missing_dimensions), set(REVIEW_DIMENSIONS))

    def test_unknown_dimension_blocks_readiness(self):
        items = list(self.complete_items())
        items[0] = CausalReviewItem(
            dimension=REVIEW_DIMENSIONS[0], outcome="UNKNOWN"
        )
        report = evaluate_causal_review("C1", tuple(items))
        self.assertEqual(report.decision, "INSUFFICIENT_EVIDENCE")

    def test_contradiction_takes_precedence(self):
        items = list(self.complete_items())
        items[0] = CausalReviewItem(
            dimension=REVIEW_DIMENSIONS[0], outcome="CONTRADICTED",
            evidence_refs=("E-CONFLICT",), reviewer_ref="REVIEWER-1",
        )
        report = evaluate_causal_review("C1", tuple(items))
        self.assertEqual(report.decision, "CONFLICTED_EVIDENCE")
        self.assertEqual(report.conflicted_dimensions, (REVIEW_DIMENSIONS[0],))

    def test_addressed_item_requires_reviewer_and_evidence(self):
        with self.assertRaises(ValueError):
            CausalReviewItem(dimension=REVIEW_DIMENSIONS[0], outcome="ADDRESSED")

    def test_duplicate_dimensions_rejected(self):
        item = CausalReviewItem(
            dimension=REVIEW_DIMENSIONS[0], outcome="UNKNOWN"
        )
        with self.assertRaises(ValueError):
            evaluate_causal_review("C1", (item, item))

    def test_unrecognized_dimension_rejected(self):
        with self.assertRaises(ValueError):
            CausalReviewItem(dimension="CAUSALITY_PROVEN", outcome="ADDRESSED")

    def test_empty_link_id_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_causal_review(" ", ())


if __name__ == "__main__":
    unittest.main()

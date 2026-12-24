"""Tests for CEI experiment design review and active-learning ranking."""
import unittest

from burhan.cei.experiment_design import (
    DESIGN_DIMENSIONS, ExperimentCandidate, ExperimentDesign,
    ExperimentDesignReviewItem, evaluate_experiment_design, rank_experiments,
)


def design(**overrides):
    values = dict(
        experiment_id="e1", hypothesis_ref="h1", objective="test cache policy",
        target_population="service-A requests", intervention="cache policy enabled",
        comparator="cache policy disabled", primary_outcome="stale read rate",
        measurement_method="predefined telemetry query",
        independent_variables=("cache_policy",), controlled_variables=("region",),
        potential_confounders=("traffic_mix",),
        confounder_mitigations=("stratify by request class",),
        success_criteria=("stale read rate below 1%",),
        failure_criteria=("stale read rate at or above 1%",),
        sample_size=1000, sample_size_rationale="power analysis documented separately",
        stopping_rule="stop at 1000 observations or 7 days",
        risk_assessment="read-only shadow measurement; rollback plan documented",
        preregistered_at="2026-12-24T10:00:00Z",
    )
    values.update(overrides)
    return ExperimentDesign(**values)


def review_items():
    return tuple(
        ExperimentDesignReviewItem(
            dimension=dimension, outcome="ADDRESSED",
            evidence_refs=("review-evidence:" + dimension,),
            reviewer_ref="reviewer:independent-1",
        )
        for dimension in DESIGN_DIMENSIONS
    )


class ExperimentDesignTests(unittest.TestCase):
    def test_valid_design_requires_approval(self):
        item = design()
        self.assertTrue(item.approval_required)

    def test_approval_cannot_be_disabled(self):
        with self.assertRaises(ValueError):
            design(approval_required=False)

    def test_missing_confounder_mitigation_rejected(self):
        with self.assertRaises(ValueError):
            design(confounder_mitigations=())

    def test_sample_size_must_be_positive_integer(self):
        with self.assertRaises(ValueError):
            design(sample_size=0)
        with self.assertRaises(ValueError):
            design(sample_size=True)

    def test_criteria_and_variables_must_be_explicit(self):
        with self.assertRaises(ValueError):
            design(success_criteria=())
        with self.assertRaises(ValueError):
            design(independent_variables=())

    def test_invalid_preregistration_timestamp_rejected(self):
        with self.assertRaises(ValueError):
            design(preregistered_at="2026-12-24")

    def test_review_requires_all_dimensions_for_readiness(self):
        result = evaluate_experiment_design(design(), review_items())
        self.assertEqual(result.decision, "READY_FOR_INDEPENDENT_REVIEW")
        self.assertEqual(result.missing_dimensions, ())

    def test_incomplete_review_is_insufficient(self):
        result = evaluate_experiment_design(design(), review_items()[:-1])
        self.assertEqual(result.decision, "INSUFFICIENT_DESIGN")
        self.assertTrue(result.missing_dimensions)

    def test_contradiction_takes_precedence(self):
        items = list(review_items())
        first = items[0]
        items[0] = ExperimentDesignReviewItem(
            first.dimension, "CONTRADICTED", ("evidence:conflict",), "reviewer:1"
        )
        result = evaluate_experiment_design(design(), tuple(items))
        self.assertEqual(result.decision, "CONFLICTED_DESIGN")

    def test_duplicate_review_dimensions_rejected(self):
        item = review_items()[0]
        with self.assertRaises(ValueError):
            evaluate_experiment_design(design(), (item, item))

    def test_addressed_review_requires_evidence_and_reviewer(self):
        with self.assertRaises(ValueError):
            ExperimentDesignReviewItem("SAMPLE_SIZE", "ADDRESSED")

    def test_review_does_not_change_approval_requirement(self):
        evaluate_experiment_design(design(), review_items())
        self.assertTrue(design().approval_required)

    def test_candidate_metrics_are_bounded(self):
        with self.assertRaises(ValueError):
            ExperimentCandidate("c1", "h1", "scope", 1.1, 0.2, 0.1, 0.9)

    def test_ranking_is_deterministic_and_uses_declared_formula(self):
        a = ExperimentCandidate("a", "h1", "scope", 0.9, 0.2, 0.1, 0.8)
        b = ExperimentCandidate("b", "h1", "scope", 0.7, 0.1, 0.05, 1.0)
        result = rank_experiments((a, b), cost_weight=0.25, risk_weight=0.5)
        self.assertEqual(tuple(x.candidate.candidate_id for x in result), ("b", "a"))
        self.assertAlmostEqual(result[0].priority_score, 0.7 * 1.0 - 0.25 * 0.1 - 0.5 * 0.05)
        self.assertAlmostEqual(result[1].priority_score, 0.9 * 0.8 - 0.25 * 0.2 - 0.5 * 0.1)

    def test_high_risk_is_penalized(self):
        low = ExperimentCandidate("low", "h1", "scope", 0.7, 0.2, 0.0, 1.0)
        high = ExperimentCandidate("high", "h1", "scope", 0.7, 0.2, 1.0, 1.0)
        result = rank_experiments((high, low))
        self.assertEqual(result[0].candidate.candidate_id, "low")

    def test_duplicate_candidate_ids_rejected(self):
        item = ExperimentCandidate("c1", "h1", "scope", 0.5, 0.5, 0.5, 0.5)
        with self.assertRaises(ValueError):
            rank_experiments((item, item))

    def test_invalid_weights_rejected(self):
        with self.assertRaises(ValueError):
            rank_experiments((), risk_weight=2.0)

    def test_empty_candidates_return_empty_tuple(self):
        self.assertEqual(rank_experiments(()), ())


if __name__ == "__main__":
    unittest.main()

"""Acceptance tests for pre-registered predictions and calibration."""
import unittest
from burhan.cei.prediction_engine import (
    PredictionRegistration, PredictionObservation,
    evaluate_prediction, build_calibration_report,
)


def registration(pid="p1", probability=0.8):
    return PredictionRegistration(
        prediction_id=pid, hypothesis_ref="h1",
        proposition="cache invalidation reduces stale reads",
        predicted_event="stale read rate below threshold",
        probability=probability, scope="service-A:v1",
        preregistered_at="2026-12-24T10:00:00Z",
        evaluation_deadline="2026-12-31T23:59:59Z",
        criteria=("stale-read-rate<0.01",),
    )


def observation(pid="p1", observed=True, oid="o1", scope="service-A:v1",
                when="2026-12-25T10:00:00Z"):
    return PredictionObservation(
        observation_id=oid, prediction_ref=pid, observed_event=observed,
        observed_at=when, evidence_refs=("report:"+oid,), scope=scope,
    )


class PredictionEngineTests(unittest.TestCase):
    def test_registration_and_probability_bounds(self):
        self.assertEqual(registration().prediction_id, "p1")
        with self.assertRaises(ValueError):
            registration(probability=1.1)

    def test_deadline_must_follow_preregistration(self):
        with self.assertRaises(ValueError):
            PredictionRegistration("p", "h", "claim", "event", 0.5, "scope",
                "2026-12-24T10:00:00Z", "2026-12-24T09:00:00Z")

    def test_observation_requires_evidence(self):
        with self.assertRaises(ValueError):
            PredictionObservation("o", "p1", True, "2026-12-25T10:00:00Z", (), "service-A:v1")

    def test_positive_and_negative_outcomes_are_scored(self):
        yes = evaluate_prediction(registration(), observation())
        no = evaluate_prediction(registration("p2", 0.8), observation("p2", False, "o2"))
        self.assertAlmostEqual(yes.brier_score, 0.04)
        self.assertEqual(yes.outcome, "CONFIRMED")
        self.assertEqual(no.outcome, "NOT_OBSERVED")
        self.assertAlmostEqual(no.brier_score, 0.64)

    def test_wrong_prediction_and_scope_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_prediction(registration(), observation("other"))
        with self.assertRaises(ValueError):
            evaluate_prediction(registration(), observation(scope="other"))

    def test_observation_must_follow_registration_and_meet_deadline(self):
        with self.assertRaises(ValueError):
            evaluate_prediction(registration(), observation(when="2026-12-24T09:59:59Z"))
        with self.assertRaises(ValueError):
            evaluate_prediction(registration(), observation(when="2027-01-01T00:00:00Z"))

    def test_calibration_aggregates_distinct_predictions(self):
        results = (
            evaluate_prediction(registration("p1", 0.8), observation("p1", True, "o1")),
            evaluate_prediction(registration("p2", 0.8), observation("p2", False, "o2")),
        )
        report = build_calibration_report(results, minimum_sample_size=2)
        self.assertEqual(report.sample_count, 2)
        self.assertAlmostEqual(report.mean_brier_score, 0.34)
        self.assertAlmostEqual(report.observed_frequency, 0.5)
        self.assertAlmostEqual(report.mean_forecast_probability, 0.8)
        self.assertAlmostEqual(report.calibration_error, 0.3)
        self.assertIn("threshold met", report.minimum_sample_notice)

    def test_empty_sample_returns_unknown_metrics(self):
        report = build_calibration_report(())
        self.assertEqual(report.sample_count, 0)
        self.assertIsNone(report.mean_brier_score)
        self.assertIsNone(report.calibration_error)

    def test_duplicate_evaluation_and_invalid_minimum_rejected(self):
        result = evaluate_prediction(registration(), observation())
        with self.assertRaises(ValueError):
            build_calibration_report((result, result))
        with self.assertRaises(ValueError):
            build_calibration_report((result,), minimum_sample_size=0)

    def test_small_sample_is_flagged(self):
        result = evaluate_prediction(registration(), observation())
        report = build_calibration_report((result,), minimum_sample_size=20)
        self.assertIn("Insufficient sample", report.minimum_sample_notice)


if __name__ == "__main__":
    unittest.main()

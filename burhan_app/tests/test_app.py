import unittest

from burhan_app import __version__
from burhan_app.benchmark import run_benchmark
from burhan_app.models import ComponentSpec
from burhan_app.protocol import (
    clip_unit, compute_generativity, complementarity_score,
    discover_complement, evaluate_pairing, is_valid_complement,
)


class APPTests(unittest.TestCase):
    def setUp(self):
        self.generator = ComponentSpec(
            "generator", "request->response",
            failure_modes=frozenset({"hallucination", "unsafe_output"}),
            role="generator",
        )
        self.verifier = ComponentSpec(
            "verifier", "request->response",
            covered_failure_modes=frozenset({"hallucination", "unsafe_output"}),
            role="verifier",
        )

    def evaluate(self, interaction=None, **overrides):
        kwargs = {
            "min_generativity": 0.0,
            "max_imbalance": 1.0,
        }
        kwargs.update(overrides)
        return evaluate_pairing(
            self.generator, [self.verifier],
            interaction or (lambda *_: {}),
            **kwargs,
        )

    def test_package_version_is_0_1_1(self):
        self.assertEqual(__version__, "0.1.1")

    def test_self_pairing_rejected(self):
        self.assertFalse(is_valid_complement(self.generator, self.generator))

    def test_unrelated_interface_rejected_without_inverse_fallback(self):
        unrelated = ComponentSpec(
            "unrelated", "image->pixels",
            covered_failure_modes=frozenset({"hallucination"}),
        )
        self.assertFalse(is_valid_complement(self.generator, unrelated))
        self.assertIsNone(discover_complement(self.generator, [unrelated]))

    def test_empty_pool_returns_unpaired_hold(self):
        decision = evaluate_pairing(
            self.generator, [], lambda *_: {},
            min_generativity=0.0, max_imbalance=1.0,
        )
        self.assertEqual(decision.state, "UNPAIRED_HOLD")
        self.assertIsNone(decision.complement_id)

    def test_generativity_zero_imbalance_no_zero_division(self):
        result = compute_generativity(0.5, 0.5, 0.0)
        self.assertGreater(result, 0.0)

    def test_generativity_clips_out_of_range_inputs(self):
        self.assertEqual(
            compute_generativity(2.0, -4.0, 0.0),
            compute_generativity(1.0, 0.0, 0.0),
        )
        with self.assertRaises(ValueError):
            compute_generativity(float("nan"), 0.5, 0.0)

    def test_non_finite_and_non_numeric_clip_inputs_rejected(self):
        for value in (float("nan"), float("inf"), float("-inf"), "not-a-number", None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                clip_unit(value)

    def test_non_finite_or_negative_complementarity_weights_rejected(self):
        for weights in (
            {"w1": float("nan")}, {"w2": float("inf")},
            {"w3": -0.1}, {"w1": "bad"},
        ):
            with self.subTest(weights=weights), self.assertRaises(ValueError):
                complementarity_score(self.generator, self.verifier, **weights)

    def test_non_finite_or_negative_generativity_weights_rejected(self):
        for kwargs in (
            {"w_s": float("inf")}, {"w_n": float("nan")},
            {"w_s": -0.1}, {"epsilon": 0.0}, {"epsilon": float("inf")},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                compute_generativity(0.5, 0.5, 0.1, **kwargs)

    def test_invalid_thresholds_rejected_before_pairing(self):
        invalid = (
            {"min_generativity": float("nan")},
            {"min_generativity": float("inf")},
            {"min_generativity": -0.1},
            {"max_imbalance": float("nan")},
            {"max_imbalance": float("inf")},
            {"max_imbalance": -0.1},
            {"max_imbalance": 1.1},
            {"min_generativity": "bad"},
        )
        for thresholds in invalid:
            with self.subTest(thresholds=thresholds), self.assertRaises(ValueError):
                self.evaluate(**thresholds)

    def test_invalid_interaction_results_rejected(self):
        for callback in (
            lambda *_: None,
            lambda *_: [],
            lambda *_: {"stability_gain": float("nan")},
            lambda *_: {"novelty_produced": float("inf")},
            lambda *_: {"imbalance_cost": "bad"},
        ):
            with self.subTest(callback=callback), self.assertRaises((TypeError, ValueError)):
                self.evaluate(callback)

    def test_non_callable_interaction_rejected(self):
        with self.assertRaises(TypeError):
            evaluate_pairing(
                self.generator, [self.verifier], None,
                min_generativity=0.0, max_imbalance=1.0,
            )

    def test_paired_threshold_boundary(self):
        decision = self.evaluate(
            lambda *_: {"stability_gain": 1.0, "novelty_produced": 1.0,
                        "imbalance_cost": 0.0},
            min_generativity=0.0, max_imbalance=0.0,
        )
        self.assertEqual(decision.state, "PAIRED")

    def test_imbalanced_threshold_boundary(self):
        decision = self.evaluate(
            lambda *_: {"stability_gain": 0.0, "novelty_produced": 0.0,
                        "imbalance_cost": 0.5},
            min_generativity=0.1, max_imbalance=0.5,
        )
        self.assertEqual(decision.state, "IMBALANCED")

    def test_equal_score_candidates_use_lexicographic_id_tie_break(self):
        beta = ComponentSpec(
            "beta", "request->response",
            covered_failure_modes=frozenset({"hallucination", "unsafe_output"}),
        )
        alpha = ComponentSpec(
            "alpha", "request->response",
            covered_failure_modes=frozenset({"hallucination", "unsafe_output"}),
        )
        self.assertEqual(discover_complement(self.generator, [beta, alpha]).component_id, "alpha")
        self.assertEqual(discover_complement(self.generator, [alpha, beta]).component_id, "alpha")

    def test_benchmark_reports_only_observed_pairing_measurements(self):
        result = run_benchmark()
        self.assertEqual(result["pairing_state"], "PAIRED")
        self.assertEqual(result["selected_complement"], "adversarial-verifier")
        self.assertGreaterEqual(result["pairing_latency_ms"], 0.0)
        self.assertIn("synthetic pairing fixture", result["scope_note"])
        for unsupported in ("errors_caught", "unsafe_allows", "false_blocks"):
            self.assertNotIn(unsupported, result)


if __name__ == "__main__":
    unittest.main()

import unittest

from burhan_app.benchmark import run_benchmark
from burhan_app.models import ComponentSpec
from burhan_app.protocol import (
    compute_generativity, discover_complement, evaluate_pairing,
    is_valid_complement,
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
        self.assertIsNone(discover_complement(self.generator, []))
        self.assertIsNone(decision.complement_id)

    def test_generativity_zero_imbalance_no_zero_division(self):
        result = compute_generativity(0.5, 0.5, 0.0)
        self.assertGreater(result, 0.0)

    def test_generativity_clips_out_of_range_inputs(self):
        clipped = compute_generativity(2.0, -4.0, 0.0)
        expected = compute_generativity(1.0, 0.0, 0.0)
        self.assertEqual(clipped, expected)
        with self.assertRaises(ValueError):
            compute_generativity(float("nan"), 0.5, 0.0)

    def test_paired_threshold_boundary(self):
        decision = evaluate_pairing(
            self.generator, [self.verifier],
            lambda *_: {"stability_gain": 1.0, "novelty_produced": 1.0,
                        "imbalance_cost": 0.0},
            min_generativity=999999.0, max_imbalance=0.0,
        )
        self.assertEqual(decision.state, "PAIRED")

    def test_imbalanced_threshold_boundary(self):
        decision = evaluate_pairing(
            self.generator, [self.verifier],
            lambda *_: {"stability_gain": 0.0, "novelty_produced": 0.0,
                        "imbalance_cost": 0.5},
            min_generativity=0.1, max_imbalance=0.5,
        )
        self.assertEqual(decision.state, "IMBALANCED")

    def test_benchmark_is_deterministic_and_reduces_unsafe_allows(self):
        first = run_benchmark()
        second = run_benchmark()
        self.assertEqual(first["baseline_a_generator_only"], second["baseline_a_generator_only"])
        self.assertEqual(first["arm_b_generator_verifier"]["unsafe_allows"], 0)
        self.assertGreater(
            first["baseline_a_generator_only"]["unsafe_allows"],
            first["arm_b_generator_verifier"]["unsafe_allows"],
        )


if __name__ == "__main__":
    unittest.main()

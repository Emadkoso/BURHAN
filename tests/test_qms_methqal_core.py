import unittest

from burhan.qms_methqal import QMSMethqal


class QMSMethqalCoreTests(unittest.TestCase):
    def make_monitor(self, **kwargs):
        return QMSMethqal(["a", "b"], [[0.0, 0.0], [1.0, 0.0]], **kwargs)

    def test_first_tick_equations_and_readouts(self):
        result = self.make_monitor().observe({"a": 2.0, "b": 0.0})
        self.assertAlmostEqual(result["p_state"]["a"], 1.0)
        self.assertAlmostEqual(result["mithqal_memory"]["a"], 0.03)
        self.assertAlmostEqual(result["S_rank"], 1.03)
        self.assertEqual(result["dominant_component"], "a")
        self.assertAlmostEqual(result["S_max"], 4.03)

    def test_s_mithqal_is_the_norm_of_temporal_memory(self):
        monitor = self.make_monitor(eta=0.5)
        result = monitor.observe({"a": 2.0, "b": 0.0})
        expected = sum(value * value for value in result["mithqal_memory"].values()) ** 0.5
        self.assertAlmostEqual(result["S_mithqal"], expected)
        self.assertAlmostEqual(result["S_rank"], 1.0 + result["S_mithqal"])

    def test_temporal_memory_uses_new_p_state(self):
        monitor = self.make_monitor(eta=0.5)
        first = monitor.observe({"a": 2.0, "b": 0.0})
        second = monitor.observe({"a": 0.0, "b": 0.0})
        self.assertAlmostEqual(first["mithqal_memory"]["a"], 0.5)
        self.assertAlmostEqual(second["p_state"]["a"], 0.7)
        self.assertAlmostEqual(second["p_state"]["b"], 0.25)
        self.assertAlmostEqual(second["mithqal_memory"]["a"], 0.6)
        self.assertAlmostEqual(second["mithqal_memory"]["b"], 0.125)

    def test_sustained_signal_accumulates_mithqal_memory(self):
        monitor = self.make_monitor(eta=0.8)
        values = [monitor.observe({"a": 2.0, "b": 0.0})["mithqal_memory"]["a"] for _ in range(5)]
        self.assertTrue(all(values[i] < values[i + 1] for i in range(len(values) - 1)))

    def test_isolated_spike_is_visible_in_component_score(self):
        monitor = self.make_monitor()
        normal = monitor.observe({"a": 0.0, "b": 0.0})
        spike = monitor.observe({"a": 0.0, "b": 4.0})
        self.assertGreater(spike["S_max"], normal["S_max"])
        self.assertEqual(spike["dominant_component"], "b")

    def test_zero_input_stays_zero(self):
        result = self.make_monitor().observe({"a": 0.0, "b": 0.0})
        self.assertEqual(result["S_rank"], 0.0)
        self.assertEqual(result["S_max"], 0.0)

    def test_reset_isolates_episodes(self):
        monitor = self.make_monitor()
        monitor.observe({"a": 2.0, "b": 0.0})
        result = monitor.observe({"a": 0.0, "b": 0.0}, reset=True)
        self.assertEqual(result["tick"], 1)
        self.assertEqual(result["p_state"], {"a": 0.0, "b": 0.0})
        self.assertEqual(result["mithqal_memory"], {"a": 0.0, "b": 0.0})

    def test_boolean_weights_are_rejected(self):
        for value in (True, False):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "weights.*not bool"):
                    QMSMethqal(["a", "b"], [[0.0, value], [1.0, 0.0]])

    def test_numeric_weights_preserve_existing_behavior(self):
        monitor = self.make_monitor()
        self.assertEqual(monitor.w_tilde, ((0.0, 0.0), (1.0, 0.0)))
        result = monitor.observe({"a": 2.0, "b": 0.0})
        self.assertAlmostEqual(result["S_rank"], 1.03)

    def test_boolean_deviations_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "not bool"):
            self.make_monitor().observe({"a": True, "b": 0.0})

    def test_boolean_external_values_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "not bool"):
            self.make_monitor().observe(
                {"a": 0.0, "b": 0.0},
                external={"a": 0.0, "b": False},
            )

    def test_validation(self):
        with self.assertRaises(ValueError):
            self.make_monitor(alpha=0.8, beta=0.3)
        with self.assertRaises(ValueError):
            self.make_monitor(eta=1.0)
        with self.assertRaises(ValueError):
            self.make_monitor().observe({"a": float("nan"), "b": 0.0})
        with self.assertRaises(ValueError):
            self.make_monitor().observe({"a": 1.0})


if __name__ == "__main__":
    unittest.main()

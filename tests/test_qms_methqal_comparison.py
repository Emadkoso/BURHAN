import unittest

from benchmarks.qms_methqal_vs_cim_v1 import run_scenario


class QMSMethqalComparisonTests(unittest.TestCase):
    def test_benchmark_is_deterministic_and_reports_both_scenarios(self):
        first = run_scenario("persistent_low")
        second = run_scenario("persistent_low")
        self.assertEqual(first, second)
        self.assertIn("cim_v1_ap", first)
        self.assertIn("qms_methqal_eta_0_97_ap", first)
        self.assertIn("qms_methqal_eta_0_95_ap", first)

    def test_benchmark_rejects_unknown_scenario(self):
        with self.assertRaises(ValueError):
            run_scenario("unknown")


if __name__ == "__main__":
    unittest.main()

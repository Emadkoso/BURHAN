import unittest

from burhan_epli.benchmark import run_benchmark


class EPLIBenchmarkTests(unittest.TestCase):
    def test_fixed_fixture_reports_both_baselines(self):
        result = run_benchmark()
        self.assertEqual(result["dataset_id"], "epli-fixed-v1")
        self.assertIn("recall_at_10", result["baseline"])
        self.assertIn("recall_at_10", result["epli"])
        self.assertGreater(result["epli"]["raw_bytes"], 0)
        self.assertGreater(result["epli"]["total_storage_bytes"], result["epli"]["raw_bytes"])


if __name__ == "__main__":
    unittest.main()

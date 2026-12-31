import unittest
from research.v30_discovery.benchmark import fit, score, run

class BenchmarkTests(unittest.TestCase):
    def test_fit_and_generalize(self):
        expr, cost = fit([(x, x*x+1) for x in range(-3,4)])
        self.assertIsNotNone(expr)
        self.assertGreater(cost, 0)
        self.assertEqual(score(expr, [(10,101),(-10,101)]), 1.0)

    def test_budget(self):
        self.assertEqual(fit([(0,999)], 1), (None,1))
        self.assertEqual(fit([], 10), (None,0))

    def test_determinism(self):
        self.assertEqual(run(30), run(30))
        self.assertTrue(all(r["holdout_accuracy"] == 1 for r in run(30)))

if __name__ == "__main__":
    unittest.main()

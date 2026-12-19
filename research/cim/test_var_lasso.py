import unittest
from var_lasso import fit, forecast, run
from synthetic import episode


class VarTests(unittest.TestCase):
    def test_forecast(self):
        models = fit([episode(0, steps=30)], lags=2)
        score = forecast(models, [[0.1]*6]*2, 3, lags=2)
        self.assertTrue(0 <= score <= 1)

    def test_disjoint(self):
        with self.assertRaises(ValueError):
            run(train_seeds=[1], test_seeds=[1])

    def test_window(self):
        result = run(2, train_seeds=[0], test_seeds=[1], steps=15)
        self.assertEqual(result["n"], 10)
        self.assertTrue(0 <= result["mse"] <= 1)

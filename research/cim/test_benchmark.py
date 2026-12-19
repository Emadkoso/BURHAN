import unittest
from benchmark import average_precision, features, fit_lasso, predict, run
from synthetic import episode


class BenchmarkTests(unittest.TestCase):
    def test_ap_ties(self):
        self.assertAlmostEqual(average_precision([1,0],[0.5,0.5]),0.5)
        self.assertIsNone(average_precision([0,0],[0.1,0.2]))

    def test_lasso(self):
        x = [[0.0],[1.0],[2.0],[3.0]]
        model = fit_lasso(x,[0,1,2,3],penalty=0.0)
        self.assertAlmostEqual(predict(model,x)[2],2.0)

    def test_no_future_features(self):
        obs,resets,_ = episode(7,steps=20)
        for kind in ("cim","cim_reset","lags"):
            full = features(obs,resets,kind,1)
            prefix = features(obs[:10],resets[:10],kind,1)
            self.assertEqual(full[:9],prefix)

    def test_disjoint(self):
        with self.assertRaises(ValueError):
            run(train_seeds=[1],test_seeds=[1])

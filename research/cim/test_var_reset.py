import unittest
from var_reset import augment, forecast, run

class ResetBaselineTests(unittest.TestCase):
    def test_memory(self):
        rows=augment([[1.,2.],[3.,4.]],[[False,False],[True,False]])
        self.assertEqual(rows[1][4],0.)
        self.assertAlmostEqual(rows[1][5],5.92)
    def test_no_overlap(self):
        with self.assertRaises(ValueError):
            run(train_seeds=[1],test_seeds=[1])
    def test_forecast_validation(self):
        with self.assertRaises(ValueError):
            forecast([],[],1)
    def test_small_run(self):
        result=run(1,[1,2],[3],steps=25)
        self.assertGreater(result["n"],0)
        self.assertTrue(0 <= result["mse"] <= 1)

if __name__ == "__main__":
    unittest.main()

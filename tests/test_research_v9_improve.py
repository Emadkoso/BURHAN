import unittest
from burhan_research_v9 import World, explore
from burhan_research_v9.self_improve import SelfImprover

class TestImprovement(unittest.TestCase):
    def test_policy_selection(self):
        train = explore(World(20), 200, 21)
        val = explore(World(22), 100, 23)
        test = explore(World(24), 100, 25)
        learner = SelfImprover().fit(train, val)
        self.assertEqual(len(learner.trials), 12)
        self.assertLess(learner.evaluate(test), 0.2)

    def test_unfitted(self):
        with self.assertRaises(ValueError):
            SelfImprover().predict(0, 0)

if __name__ == "__main__":
    unittest.main()

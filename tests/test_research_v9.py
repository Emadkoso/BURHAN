import unittest
from burhan_research_v9 import World, explore, Discovery, Concept

class TestV9(unittest.TestCase):
    def test_reproducible(self):
        self.assertEqual(explore(World(3), 40, 9), explore(World(3), 40, 9))

    def test_concept(self):
        self.assertEqual(Concept((1.5, 3.5)).symbol(3), 1)

    def test_discovery(self):
        train = explore(World(10), 300, 11)
        val = explore(World(12), 150, 13)
        test = explore(World(14), 150, 15)
        model = Discovery().fit(train, val)
        self.assertLess(model.evaluate(test), 0.2)
        self.assertTrue(model.history)

    def test_empty(self):
        with self.assertRaises(ValueError):
            Discovery().fit([], [])

if __name__ == "__main__":
    unittest.main()

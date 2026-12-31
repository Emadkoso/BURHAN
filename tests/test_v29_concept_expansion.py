import unittest
from research.v29_concept_expansion import interpolate, expand, select_validated


class ExpansionTests(unittest.TestCase):
    def test_quadratic(self):
        p = interpolate([(0, 1), (1, 4), (2, 9)])
        self.assertAlmostEqual(p(3), 16)

    def test_expand_and_validate(self):
        models = expand([(0, 1), (1, 4), (2, 9)])
        p = select_validated(models, [(3, 16), (4, 25)], 1e-8)
        self.assertIsNotNone(p)
        self.assertAlmostEqual(p(5), 36)

    def test_no_match(self):
        self.assertIsNone(select_validated(expand([(0, 0), (1, 1)]), [(2, 9)], 0))

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            interpolate([(1, 1), (1, 2)])

    def test_empty_validation(self):
        with self.assertRaises(ValueError):
            select_validated([], [], 0)

    def test_degree_limit(self):
        self.assertEqual(len(expand([(0, 1), (1, 4), (2, 9)], 1)), 2)


if __name__ == "__main__":
    unittest.main()

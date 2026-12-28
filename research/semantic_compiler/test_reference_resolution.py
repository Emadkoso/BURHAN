import unittest
from .reference_resolution import Mention, resolve

class ReferenceTests(unittest.TestCase):
    def setUp(self):
        self.a = Mention("a", "s", 1, "m", "sg")
        self.b = Mention("b", "s", 2, "m", "sg")
        self.c = Mention("c", "s", 3, "f", "sg")

    def test_ambiguous(self):
        r = resolve([self.a, self.b], "s", 4, "m", "sg", True)
        self.assertEqual(r.status, "AMBIGUOUS")
        self.assertEqual(r.candidates, ("a", "b"))

    def test_unique_complete(self):
        r = resolve([self.a, self.c], "s", 4, "f", "sg", True)
        self.assertEqual((r.status, r.candidates, r.excluded),
                         ("RESOLVED", ("c",), ("a",)))

    def test_incomplete(self):
        self.assertEqual(resolve([self.a], "s", 4).status, "POSSIBLE")
        self.assertEqual(resolve([], "s", 4).status, "UNKNOWN")
        self.assertEqual(resolve([], "s", 4, complete=True).status, "NO_MATCH")

    def test_unknown_features(self):
        x = Mention("x", "s", 2)
        self.assertEqual(resolve([self.a, x], "s", 4, "m", "sg", True).status,
                         "AMBIGUOUS")

    def test_scope_and_order(self):
        x = Mention("x", "other", 1, "m", "sg")
        r = resolve([self.a, self.b, x], "s", 2, complete=True)
        self.assertEqual(r.candidates, ("a",))

    def test_number(self):
        x = Mention("x", "s", 2, "m", "du")
        self.assertEqual(resolve([self.a, x], "s", 4, number="du",
                                 complete=True).candidates, ("x",))

    def test_invalid(self):
        with self.assertRaises(ValueError):
            resolve([self.a, self.a], "s", 4)
        with self.assertRaises(ValueError):
            Mention("x", "s", 1, "invalid")
        with self.assertRaises(ValueError):
            resolve([], "s", -1)

if __name__ == "__main__":
    unittest.main()

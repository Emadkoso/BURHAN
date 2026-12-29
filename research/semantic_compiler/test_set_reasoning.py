import unittest
from .set_reasoning import Relation, evaluate

class SetReasoningTests(unittest.TestCase):
    def r(self, kind, a, b, scope="default"):
        return Relation(kind, a, b, scope, a + ":" + b)

    def status(self, facts, kind, a, b, scope="default"):
        return evaluate(facts, self.r(kind, a, b, scope))[0]

    def test_transitivity(self):
        f = [self.r("all", "A", "B"), self.r("all", "B", "C")]
        self.assertEqual(self.status(f, "all", "A", "C"), "ENTAILED")
        self.assertEqual(self.status(f, "some", "A", "C"), "UNKNOWN")

    def test_witness_propagation(self):
        f = [self.r("some", "A", "B"), self.r("all", "B", "C")]
        self.assertEqual(self.status(f, "some", "A", "C"), "ENTAILED")
        self.assertEqual(self.status(f, "all", "A", "C"), "UNKNOWN")

    def test_disjoint_inheritance(self):
        f = [self.r("all", "A", "B"), self.r("none", "B", "C")]
        self.assertEqual(self.status(f, "none", "A", "C"), "ENTAILED")
        self.assertEqual(self.status(f, "some", "A", "C"), "REFUTED")

    def test_inconsistency(self):
        f = [self.r("all", "A", "B"), self.r("none", "B", "C"),
             self.r("some", "A", "C")]
        self.assertEqual(self.status(f, "all", "X", "Y"), "INCONSISTENT")

    def test_empty_class(self):
        f = [self.r("all", "A", "B"), self.r("none", "A", "B")]
        self.assertEqual(self.status(f, "all", "A", "C"), "ENTAILED")
        self.assertEqual(self.status(f, "some", "A", "A"), "REFUTED")
        self.assertEqual(self.status(f, "all", "B", "C"), "UNKNOWN")

    def test_counterexample_and_scope(self):
        f = [self.r("some", "A", "B"), self.r("none", "B", "C")]
        self.assertEqual(self.status(f, "all", "A", "C"), "REFUTED")
        self.assertEqual(self.status(f, "all", "A", "C", "other"), "UNKNOWN")

    def test_invalid(self):
        with self.assertRaises(ValueError):
            self.r("unknown", "A", "B")

if __name__ == "__main__":
    unittest.main()

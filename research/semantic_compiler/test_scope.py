import unittest
from .scope import Scope, ScopedGraphs

class ScopeTests(unittest.TestCase):
    def setUp(self):
        self.g = ScopedGraphs()
        self.a = Scope("day1", "age")
        self.b = Scope("day2", "age")
        self.c = Scope("day1", "other")
        self.text = "أحمد أكبر من خالد"

    def test_isolation(self):
        self.assertTrue(self.g.add(self.a, self.text, "e1"))
        self.assertEqual(self.g.query(self.a, self.text)["status"], "SUPPORTED")
        for scope in (self.b, self.c):
            self.assertEqual(self.g.query(scope, self.text)["status"], "UNKNOWN")

    def test_no_cross_scope_chain(self):
        self.g.add(self.a, self.text, "e1")
        self.g.add(self.b, "خالد أكبر من محمد", "e2")
        self.assertEqual(self.g.query(self.a, "أحمد أكبر من محمد")["status"], "UNKNOWN")

    def test_no_implicit_scope(self):
        with self.assertRaises(TypeError):
            self.g.add(None, self.text, "e")
        with self.assertRaises(ValueError):
            Scope("", "age")

    def test_local_conflict(self):
        self.g.add(self.a, self.text, "e1")
        self.g.add(self.a, "خالد أكبر من أحمد", "e2")
        self.g.add(self.b, self.text, "e3")
        self.assertEqual(self.g.query(self.a, self.text)["status"], "INCONSISTENT")
        self.assertEqual(self.g.query(self.b, self.text)["status"], "SUPPORTED")

if __name__ == "__main__":
    unittest.main()

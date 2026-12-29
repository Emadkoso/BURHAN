import unittest
from .scope import Scope, ScopedGraphs
from .scoped_rules import evaluate_in_scope

class ScopedRuleTests(unittest.TestCase):
    def test_guard_cannot_leak(self):
        stores = ScopedGraphs()
        a, b = Scope("day1", "age"), Scope("day2", "age")
        stores.add(a, "محمد أكبر من عمر", "e1")
        rule = "أحمد أكبر من خالد، إلا إذا محمد أكبر من عمر"
        self.assertEqual(evaluate_in_scope(rule, a, stores)["status"], "EXCEPTION_ACTIVE")
        self.assertEqual(evaluate_in_scope(rule, b, stores)["status"], "UNKNOWN")
        self.assertEqual(stores.query(a, "أحمد أكبر من خالد")["status"], "UNKNOWN")

    def test_conflict_is_local(self):
        stores = ScopedGraphs()
        a, b = Scope("day1", "age"), Scope("day2", "age")
        stores.add(a, "محمد أكبر من عمر", "e1")
        stores.add(a, "عمر أكبر من محمد", "e2")
        stores.add(b, "عمر أكبر من محمد", "e3")
        rule = "أحمد أكبر من خالد، إلا إذا محمد أكبر من عمر"
        self.assertEqual(evaluate_in_scope(rule, a, stores)["status"], "INCONSISTENT")
        self.assertEqual(evaluate_in_scope(rule, b, stores)["status"], "BASE_APPLICABLE")

if __name__ == "__main__":
    unittest.main()

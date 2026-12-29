import unittest
from .scope import Scope, ScopedGraphs
from .conditional_eval import evaluate

RULE = "إذا أحمد أكبر من خالد، فإن محمد أكبر من عمر"

class ConditionalEvalTests(unittest.TestCase):
    def setUp(self):
        self.stores = ScopedGraphs()
        self.scope = Scope("same-time", "age")

    def test_unknown(self):
        self.assertEqual(evaluate(RULE, self.scope, self.stores)["status"], "UNKNOWN")

    def test_supported_guard_not_automatically_asserted(self):
        self.stores.add(self.scope, "أحمد أكبر من خالد", "e1")
        r = evaluate(RULE, self.scope, self.stores)
        self.assertEqual(r["status"], "CONSEQUENT_APPLICABLE")
        self.assertEqual(r["evidence"], ["e1"])
        self.assertEqual(r["consequent"].left, "محمد")
        self.assertEqual(self.stores.query(self.scope, "محمد أكبر من عمر")["status"], "UNKNOWN")

    def test_refuted_guard(self):
        self.stores.add(self.scope, "خالد أكبر من أحمد", "e2")
        self.assertEqual(evaluate(RULE, self.scope, self.stores)["status"], "ANTECEDENT_REFUTED")

    def test_conflict(self):
        self.stores.add(self.scope, "أحمد أكبر من خالد", "e1")
        self.stores.add(self.scope, "خالد أكبر من أحمد", "e2")
        self.assertEqual(evaluate(RULE, self.scope, self.stores)["status"], "INCONSISTENT")

    def test_other_scope(self):
        self.stores.add(Scope("other", "age"), "أحمد أكبر من خالد", "e1")
        self.assertEqual(evaluate(RULE, self.scope, self.stores)["status"], "UNKNOWN")

    def test_unsupported(self):
        self.assertEqual(evaluate(RULE + "؟", self.scope, self.stores)["status"], "UNKNOWN")
        with self.assertRaises(TypeError):
            evaluate(RULE, None, self.stores)

if __name__ == "__main__":
    unittest.main()

import unittest
from .exceptions import extract
from .exception_eval import evaluate
from .order_graph import OrderGraph

RULE = "أحمد أكبر من خالد، إلا إذا محمد أكبر من عمر"

class ExceptionTests(unittest.TestCase):
    def test_unknown_guard(self):
        g = OrderGraph("same age context")
        self.assertEqual(evaluate(RULE, g)["status"], "UNKNOWN")
        self.assertEqual(g.query("أحمد أكبر من خالد")["status"], "UNKNOWN")

    def test_active(self):
        g = OrderGraph("same age context")
        g.add("محمد أكبر من عمر", "e1")
        self.assertEqual(evaluate(RULE, g)["status"], "EXCEPTION_ACTIVE")
        self.assertEqual(g.query("أحمد أكبر من خالد")["status"], "UNKNOWN")

    def test_applicable_not_proven(self):
        g = OrderGraph("same age context")
        g.add("عمر أكبر من محمد", "e2")
        r = evaluate(RULE, g)
        self.assertEqual(r["status"], "BASE_APPLICABLE")
        self.assertEqual(r["evidence"], ["e2"])
        self.assertEqual(g.query("أحمد أكبر من خالد")["status"], "UNKNOWN")

    def test_inconsistent(self):
        g = OrderGraph("same age context")
        g.add("محمد أكبر من عمر", "a")
        g.add("عمر أكبر من محمد", "b")
        self.assertEqual(evaluate(RULE, g)["status"], "INCONSISTENT")

    def test_unsupported(self):
        g = OrderGraph("same age context")
        for s in ["ربما " + RULE, RULE + "؟", "قال أحمد إن " + RULE,
                  "أحمد أكبر من خالد", "أحمد أكبر من خالد، إلا إذا ربما محمد أكبر من عمر"]:
            self.assertIsNone(extract(s), s)
            self.assertEqual(evaluate(s, g)["status"], "UNKNOWN")

if __name__ == "__main__":
    unittest.main()

import unittest
from .conflict_inventory import conflict_inventory


class ConflictInventoryTests(unittest.TestCase):
    def test_conflict_and_coverage(self):
        result = conflict_inventory("علي يحب عمر. علي لا يحب عمر. نص غير مدعوم.", "doc")
        self.assertEqual(len(result["findings"]), 2)
        self.assertTrue(result["unsupported_spans"])
        self.assertEqual(len(result["findings"][0]["evidence"]), 2)

    def test_no_conflict(self):
        self.assertEqual(conflict_inventory("علي يحب عمر.", "doc")["findings"], [])

    def test_order_cycle(self):
        result = conflict_inventory("طول علي أكبر من طول عمر. طول عمر أكبر من طول علي.", "doc")
        self.assertEqual(len(result["findings"]), 2)

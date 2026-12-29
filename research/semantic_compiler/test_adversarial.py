"""Adversarial regression suite; generated cases are NOT a blind benchmark."""
import unittest
from .semantic import parse, compare

class AdversarialTests(unittest.TestCase):
    def test_generated_cases(self):
        names = ("أحمد", "خالد", "محمد", "علي", "سارة", "عمر")
        cases = []
        for a in names:
            for b in names:
                if a == b:
                    continue
                gt = f"{a} أكبر من {b}"
                cases.extend([
                    (gt, f"{b} أصغر من {a}", "EQUIVALENT"),
                    (gt, f"{a} ليس أكبر من {b}", "CONTRADICTION"),
                    (gt, f"{b} أكبر من {a}", "CONTRADICTION"),
                    (f"{a} ليس أكبر من {b}", f"{b} ليس أكبر من {a}", "UNKNOWN"),
                    (f"ربما {gt}", gt, "UNKNOWN"),
                    (f"قال محمد إن {gt}", gt, "UNKNOWN"),
                    (gt + "؟", gt, "UNKNOWN"),
                    (f"عمر {a} يتجاوز عمر {b}", gt, "EQUIVALENT"),
                    (f"{a} أكبر من {a}", gt, "UNKNOWN"),
                    (f"عمر {a} يتجاوز عمر {a}", gt, "UNKNOWN"),
                ])
        for left, right, expected in cases:
            with self.subTest(left=left, right=right):
                self.assertEqual(compare(parse(left), parse(right)), expected)
        self.assertEqual(len(cases), 300)

if __name__ == "__main__":
    unittest.main()

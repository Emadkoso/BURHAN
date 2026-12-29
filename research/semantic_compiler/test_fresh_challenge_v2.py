"""Fresh challenge v2: fixed expectations, not a blind external benchmark.
Run: python -m unittest research.semantic_compiler.test_fresh_challenge_v2
Quran excerpts are from Ar-Ra'd 13:17 and 13:28; other cases are newly authored.
This tests bounded claims, not truth of scripture or general Arabic comprehension.
"""
import unittest
from .document_audit_v1 import audit

CASES = (
    ("عمر يحب محمد. عمر يحب محمد؟", "SUPPORTED"),
    ("خالد لا يحب علي. خالد يحب علي؟", "REFUTED"),
    ("سارة تحب عمر. سارة لا تحب عمر؟", "REFUTED"),
    ("محمد يحب خالد. محمد لا يحب خالد. محمد يحب خالد؟", "INCONSISTENT"),
    ("عمر يحب خالد. خالد يحب عمر؟", "UNKNOWN"),
    ("وزن خالد أكبر من وزن علي. وزن علي أكبر من وزن عمر. وزن خالد أكبر من وزن عمر؟", "SUPPORTED"),
    ("عمر أحمد أكبر من عمر خالد. عمر أحمد أكبر من عمر خالد؟", "SUPPORTED"),
    ("طول محمد أكبر من طول علي. وزن محمد أكبر من وزن علي؟", "UNKNOWN"),
    ("قال خالد: عمر يحب علي.\n\nعمر يحب علي؟", "UNKNOWN"),
    ("ربما عمر يحب علي. عمر يحب علي؟", "UNKNOWN"),
    ("وصل خالد. هو يحب عمر. خالد يحب عمر؟", "SUPPORTED"),
    ("وصل خالد وعلي. هو يحب عمر. خالد يحب عمر؟", "UNKNOWN"),
    ("الذين آمنوا وتطمئن قلوبهم بذكر الله ألا بذكر الله تطمئن القلوب.\n\nعمر يحب علي؟", "UNKNOWN"),
    ("فأما الزبد فيذهب جفاء وأما ما ينفع الناس فيمكث في الأرض.\n\nخالد يحب عمر؟", "UNKNOWN"),
)

def run():
    failures = []
    for i, (source, expected) in enumerate(CASES):
        rows = audit(source, "fresh-v2")
        actual = rows[-1]["status"] if rows else "NO_ROWS"
        if actual != expected:
            failures.append({"case": i, "expected": expected, "actual": actual})
    return {"total": len(CASES), "passed": len(CASES)-len(failures),
            "failures": failures, "independently_blind": False}

class FreshChallenge(unittest.TestCase):
    def test_fixed_cases(self):
        result = run()
        self.assertEqual(result["failures"], [], result)

if __name__ == "__main__":
    import json
    result = run()
    print(json.dumps(result, ensure_ascii=False))
    raise SystemExit(bool(result["failures"]))

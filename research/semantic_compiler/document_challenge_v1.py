"""Held-out-style challenge set, authored alongside implementation; NOT blind.
Run: python -m research.semantic_compiler.document_challenge_v1
"""
from .document_audit_v1 import audit

CASES = (
    ("وصل سارة. هي تحب خالد. سارة تحب خالد؟", "SUPPORTED"),
    ("وصل علي وعمر. هو يحب خالد. علي يحب خالد؟", "UNKNOWN"),
    ("علي يحب عمر. علي لا يحب عمر. علي يحب عمر؟", "INCONSISTENT"),
    ("علي يحب عمر. عمر يحب علي؟", "UNKNOWN"),
    ("طول علي أكبر من طول عمر. طول عمر أكبر من طول خالد. طول علي أكبر من طول خالد؟", "SUPPORTED"),
    ("طول علي أكبر من طول عمر. وزن علي أكبر من وزن عمر؟", "UNKNOWN"),
    ("قال خالد: علي يحب عمر.\n\nعلي يحب عمر؟", "UNKNOWN"),
    ("علي يحب عمر؟ علي يحب عمر؟", "UNKNOWN"),
)

def run():
    failures = []
    for i, (text, expected) in enumerate(CASES):
        rows = audit(text, "challenge")
        actual = rows[-1]["status"]
        if actual != expected:
            failures.append((i, expected, actual))
    return {"total": len(CASES), "passed": len(CASES)-len(failures),
            "failures": failures, "blind": False}

if __name__ == "__main__":
    import json
    result = run()
    print(json.dumps(result, ensure_ascii=False))
    raise SystemExit(bool(result["failures"]))

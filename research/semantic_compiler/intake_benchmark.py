"""Regression cases for automatic line intake; not a blind benchmark."""
from .document_intake import audit_text
from .scope import Scope

CASES = (
    ("chain", "أحمد أكبر من خالد\nخالد أكبر من محمد\nهل أحمد أكبر من محمد؟", "SUPPORTED"),
    ("reverse", "أحمد أكبر من خالد\nهل خالد أكبر من أحمد؟", "REFUTED"),
    ("unknown", "أحمد أكبر من خالد\nهل محمد أكبر من عمر؟", "UNKNOWN"),
    ("reported", "قال خالد إن أحمد أكبر من محمد\nهل أحمد أكبر من محمد؟", "UNKNOWN"),
    ("possible", "ربما أحمد أكبر من خالد\nهل أحمد أكبر من خالد؟", "UNKNOWN"),
    ("question", "هل أحمد أكبر من خالد؟\nهل أحمد أكبر من خالد؟", "UNKNOWN"),
    ("conflict", "أحمد أكبر من خالد\nخالد أكبر من أحمد\nهل أحمد أكبر من خالد؟", "INCONSISTENT"),
    ("unsupported", "الطقس جميل\nهل المطر غزير؟", "UNKNOWN"),
)

def run():
    rows = []
    for name, text, expected in CASES:
        actual = audit_text(text, Scope("benchmark", "age"))[-1].status
        rows.append(dict(case=name, expected=expected, actual=actual, passed=actual == expected))
    return dict(cases=rows, passed=sum(r["passed"] for r in rows), total=len(rows),
                warning="Authored regression only; not blind accuracy.")

if __name__ == "__main__":
    import json
    print(json.dumps(run(), ensure_ascii=False, indent=2))

"""Small authored regression benchmark; not blind or a general-language score."""
from .document_audit import audit_document
from .scope import Scope

CASES = (
    ("direct", "أحمد أكبر من خالد\nأحمد أكبر من خالد", {1:"premise",2:"query"}, "SUPPORTED"),
    ("inverse", "أحمد أكبر من خالد\nخالد أكبر من أحمد", {1:"premise",2:"query"}, "REFUTED"),
    ("chain", "أحمد أكبر من خالد\nخالد أكبر من محمد\nأحمد أكبر من محمد", {1:"premise",2:"premise",3:"query"}, "SUPPORTED"),
    ("missing", "أحمد أكبر من خالد\nمحمد أكبر من عمر", {1:"premise",2:"query"}, "UNKNOWN"),
    ("reported", "قال خالد إن أحمد أكبر من محمد\nأحمد أكبر من محمد", {1:"premise",2:"query"}, "UNKNOWN"),
    ("possible", "ربما أحمد أكبر من خالد\nأحمد أكبر من خالد", {1:"premise",2:"query"}, "UNKNOWN"),
    ("conflict", "أحمد أكبر من خالد\nخالد أكبر من أحمد\nمحمد أكبر من عمر", {1:"premise",2:"premise",3:"query"}, "INCONSISTENT"),
    ("unseen", "الطقس جميل\nهل المطر غزير؟", {1:"premise",2:"query"}, "UNKNOWN"),
)

def run():
    results = []
    for name, text, roles, expected in CASES:
        rows = audit_document(text, Scope("benchmark", "age"), roles)
        actual = rows[-1].status
        results.append({"case":name, "expected":expected, "actual":actual, "pass":actual == expected})
    return {"cases":results, "passed":sum(r["pass"] for r in results), "total":len(results),
            "warning":"Authored regression cases, not blind evaluation or general accuracy."}

if __name__ == "__main__":
    import json
    print(json.dumps(run(), ensure_ascii=False, indent=2))

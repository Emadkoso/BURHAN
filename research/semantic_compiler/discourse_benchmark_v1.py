"""Frozen challenge set for discourse audit. Author-labeled, not independently blind.
No tuning on this set without reporting a new version. UNKNOWN is abstention.
"""
from .discourse_document import audit_discourse

# premise, query, expected; supported grammar and out-of-grammar cases.
CASES = (
    ("وصل علي. هو يحب عمر", "علي يحب عمر", "SUPPORTED"),
    ("وصل عمر. هو لا يحب علي", "عمر يحب علي", "REFUTED"),
    ("وصل سارة ومحمد. هو يحب عمر", "محمد يحب عمر", "SUPPORTED"),
    ("وصل سارة ومحمد. هي تحب عمر", "سارة تحب عمر", "SUPPORTED"),
    ("وصل علي وعمر. هو يحب خالد", "علي يحب خالد", "UNKNOWN"),
    ("وصل علي. هو يحب عمر", "عمر يحب علي", "UNKNOWN"),
    ("وصل علي. هو يحب عمر", "علي لا يحب عمر", "REFUTED"),
    ("وصل علي. هو يحب عمر؟", "علي يحب عمر", "UNKNOWN"),
    ("قال خالد إن علي يحب عمر", "علي يحب عمر", "UNKNOWN"),
    ("ربما وصل علي. هو يحب عمر", "علي يحب عمر", "UNKNOWN"),
    ("وصل علي. هو يحب عمر", "علي يحب خالد", "UNKNOWN"),
    ("وصل علي. هو يحب عمر", "علي يحب عمر", "SUPPORTED"),
)

def evaluate():
    rows = []
    for premise, query, expected in CASES:
        result = audit_discourse(premise + "\n" + query, "challenge-v1",
                                 {1: "premise", 2: "query"})[1]
        rows.append({"expected": expected, "actual": result["status"],
                     "evidence": result.get("evidence", [])})
    return rows

if __name__ == "__main__":
    import json
    rows = evaluate()
    print(json.dumps({"total": len(rows), "correct": sum(r["actual"] == r["expected"] for r in rows),
                      "rows": rows}, ensure_ascii=False, indent=2))

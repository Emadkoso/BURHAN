"""Diagnostic coverage report for controlled VSO; no semantic certification."""
from .controlled_pipeline import analyze

def report(texts):
    counts = {"CANDIDATES": 0, "NO_MATCH": 0, "UNSUPPORTED": 0}
    items = []
    for text in texts:
        result = analyze(text)
        counts[result.status] += 1
        items.append({"text": text, "status": result.status,
                      "reading_count": len(result.readings),
                      "unknown_spans": [(t.start, t.end) for t in result.tokens if not t.analyses]})
    return {"counts": counts, "items": items,
            "warning": "Coverage is not accuracy; candidates are not verified claims."}
